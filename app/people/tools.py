"""Read-only tools a judging person may call.

Every tool reads a snapshot loaded before the model turn starts, so no database session
and no network call happens inside the tool loop except the one explicitly allowed:
``web_search`` on a live run. A tool never moves money and never speaks: posts
and messages are fields of the final answer, and the order still goes through the
validator and the ledger.

* ``read_section(name)``   full text of any section of the day's paper. Offered to everyone
                           whenever there is a paper, as often as they like. Stored paper, zero cost.
* ``price_history(days)``  daily closes and changes for up to 30 days, RSI(14) at the end.
* ``my_history(n)``        my last n trades and where the price was five days later.
* ``read_feed()``          posts from the people I follow, messages to me.
* ``web_search(query)``    five results, only items published on or before the day's close
                           (undated ones are dropped). Live only: a replay re-reads the stored
                           results of that day and never searches.

Each person searches through their own fixed source first (``tools.web_search.provider``
in their yaml, Tavily when unset), then Tavily, TinyFish and Keenable without repeats
(``WebSearchBudget.ladder``). Tavily is called directly with today's basic search; the others
go through Treg (``app/infra/services/treg_service.py``). The first rung with one result dated in
the week up to the close serves the call; its name and the real cost of every rung tried are
stored on the tool-call row (``make_searcher``).

Budgets: a person's ``tools`` block (``core.crowd.spec.Tools``) says which of
``price_history`` and ``web_search`` they hold; ``read_section`` is nobody's budget (owner,
2026-11-09: everyone may open any section, as often as they want). ``LOOP_GUARD`` stops only
a loop that never answers; searches are counted across the crowd.
"""
from __future__ import annotations

import asyncio
import json
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
from typing import Any, Awaitable, Callable, Optional

from pydantic import BaseModel, Field

from app.infra.services.perplexity_search import perplexity_search
from app.infra.services.tracing import trace
from app.infra.services.treg_service import (
    TregCall,
    TregItem,
    TregSearch,
    first_usable,
    normalize_tavily,
    parse_published,
)
from app.market.analytics import latest_rsi
from app.market.models import DailyPrice
from app.people.models import PersonaDayRecord, PersonaToolCall, Tools

LOOP_GUARD = 50                 # stops only a loop that never answers; not a budget
SEARCH_ASK = 10                 # results asked of a provider; every one returned is kept
SEARCH_WINDOW_DAYS = 7          # the week up to the close, sent as the providers' date filter
SEARCH_MIN_ITEMS = 1            # a rung is usable with one result, whatever its date
TAVILY_BASIC_USD = 0.0          # one credit of our free 1,000-a-month plan, which has no overage
TOOL_NAMES: tuple[str, ...] = ("read_section", "price_history", "my_history", "read_feed", "web_search", "open_notebook")

NOTEBOOK_SCHEMA = {"type": "function", "function": {
    "name": "open_notebook",
    "description": "Open your own notebook for past days: what you wrote, what you read the day as, and what you "
                   "did with your money, day by day between two dates (YYYY-MM-DD, inclusive).",
    "parameters": {"type": "object", "properties": {"from_date": {"type": "string"}, "to_date": {"type": "string"}},
                   "required": ["from_date", "to_date"]}}}


ToolCallRecord = PersonaToolCall   # the stored row; run / persona / day are filled in by the chain


def paper_sections(digest: dict[str, str | None] | None) -> list[str]:
    """The sections of the day's paper that have text, in the paper's order."""
    return [k for k, v in (digest or {}).items() if v]


def read_section_schema(sections: list[str]) -> dict:
    names = ", ".join(sections)
    return {"type": "function", "function": {
        "name": "read_section",
        "description": f"Open today's newspaper and read one section in full. Today's sections: {names}.",
        "parameters": {"type": "object", "properties": {"name": {"type": "string", "enum": list(sections),
                                                                 "description": f"one of: {names}"}},
                       "required": ["name"]}}}


def tool_schemas(tools: Tools | None, has_feed: bool, sections: list[str] | None = None) -> list[dict]:
    """OpenAI-style function schemas for the tools this person holds today. Everyone can open
    their own notebook, and everyone can read any section of the day's paper (``sections``,
    the sections with text; none = no paper, no tool)."""
    schemas = [read_section_schema(sections)] if sections else []
    if tools is None:
        return schemas + [NOTEBOOK_SCHEMA]
    if tools.price_history > 0:
        schemas.append({"type": "function", "function": {
            "name": "price_history", "description": "Daily closes and percent changes for the last N days, RSI(14) at the end.",
            "parameters": {"type": "object", "properties": {"days": {"type": "integer", "minimum": 2}}, "required": ["days"]}}})
    schemas.append({"type": "function", "function": {
        "name": "my_history", "description": "Your last N trades and where the price was five days after each.",
        "parameters": {"type": "object", "properties": {"n": {"type": "integer", "minimum": 1}}, "required": ["n"]}}})
    if has_feed:
        schemas.append({"type": "function", "function": {
            "name": "read_feed", "description": "Posts from the people you follow and messages addressed to you.",
            "parameters": {"type": "object", "properties": {}}}})
    if tools.web_search is not None and tools.web_search.per_day > 0:
        schemas.append({"type": "function", "function": {
            "name": "web_search", "description": "Look something up when you want to know more: why the price moved, whether something in your feed is true, what a headline left out. You get what was published up to now.",
            "parameters": {"type": "object", "properties": {"query": {"type": "string"}}, "required": ["query"]}}})
    schemas.append(NOTEBOOK_SCHEMA)
    return schemas


@dataclass
class ToolSnapshot:
    """Everything the tools may read, loaded before the loop. Immutable during a day."""

    day: date
    digest: dict[str, str | None] | None
    prices: list[DailyPrice]
    my_days: list[PersonaDayRecord]
    feed: list[dict] | None
    tools: Tools | None
    live: bool
    searcher: Optional[Callable[[str, str, list[str], date], Awaitable["SearchAnswer"]]] = None  # (query, topic, ladder, day)
    stored_searches: dict[str, list[dict]] = field(default_factory=dict)       # replay: query -> results
    search_budget: Optional["SearchBudget"] = None
    price_decimals: int = 2            # from the asset registry


class SearchBudget:
    """A count of the day's live searches across the crowd; no cap unless one is given."""

    def __init__(self, cap: int | None = None) -> None:
        self.cap = cap
        self.used = 0
        self._lock = asyncio.Lock()

    async def take(self) -> bool:
        async with self._lock:
            if self.cap is not None and self.used >= self.cap:
                return False
            self.used += 1
            return True


class SearchAnswer(BaseModel):
    """What a searcher returns: raw result dicts, the rung whose results they are, and the
    cost of every rung tried."""

    results: list[dict] = Field(default_factory=list)
    provider: Optional[str] = None
    cost_usd: float = 0.0
    rungs_tried: list[str] = Field(default_factory=list)


def _published_at(item: dict) -> datetime | None:
    raw = item.get("published_at") or item.get("published_date") or item.get("published") or item.get("date")
    if isinstance(raw, datetime):
        return raw if raw.tzinfo else raw.replace(tzinfo=timezone.utc)
    return parse_published(raw) if raw else None


def label_search_results(results: list[dict]) -> list[dict]:
    """Every result, each with its publication date, or "date unknown" (owner, 2026-11-09:
    nothing a search returns is dropped; the person knows today's date and reads the dates)."""
    out = []
    for item in results:
        when = _published_at(item)
        out.append({
            "title": str(item.get("title", "")), "url": str(item.get("url", "")),
            "published_date": when.astimezone(timezone.utc).isoformat() if when else "date unknown",
            "snippet": str(item.get("content") or item.get("snippet") or ""),
        })
    return out


def treg_item_result(item: TregItem) -> dict:
    """A ``TregItem`` in the dict shape ``label_search_results`` reads."""
    return {"title": item.title, "url": item.url, "published_at": item.published_at,
            "snippet": item.text or item.snippet or ""}


X_SEARCH_PROVIDERS: tuple[str, ...] = ("tikhub", "anyapi")


def make_searcher(treg: Any = None, tavily: Any = None,
                  perplexity: Any = None) -> Callable[[str, str, list[str], date], Awaitable[SearchAnswer]]:
    """The live searcher: one rung per provider of the person's ladder, through ``first_usable``.

    ``tavily`` is a ``TavilyService`` (today's basic search, called directly, so Tavily does
    not depend on Treg being up); ``treg`` a ``TregService`` for TinyFish, Keenable and Exa;
    Perplexity is searched directly with our key and the week's date filter
    (``app/infra/services/perplexity_search.py``; Treg's Perplexity row takes no date filter).
    A provider whose service is missing is left out. Every result returned is kept with its
    date (owner, 2026-11-09); a rung is usable when it returned anything.
    """
    perplexity = perplexity or perplexity_search

    async def tavily_rung(query: str, topic: str) -> TregSearch:
        result = await tavily.search(query, search_depth="basic", topic=topic, max_results=SEARCH_ASK, include_raw_content=True)
        items = normalize_tavily({"results": list(result.results)}, datetime.now(timezone.utc))
        return TregSearch(call=TregCall(endpoint_id="tavily.search", status_code=200, served_by="tavily",
                                        cost_micro=round(TAVILY_BASIC_USD * 1_000_000)), items=items)

    async def search(query: str, topic: str, ladder: list[str], day: date) -> SearchAnswer:
        start = day - timedelta(days=SEARCH_WINDOW_DAYS - 1)
        rungs = []
        for provider in ladder:
            if provider == "tavily":
                if tavily is not None:
                    rungs.append(("tavily", lambda: tavily_rung(query, topic)))
            elif provider == "perplexity":
                rungs.append(("perplexity", lambda: perplexity(query, start, day, SEARCH_ASK)))
            elif provider == "x":
                # Posts, newest first, TikHub then AnyAPI as the paper's X page. Both answer only for
                # whole UTC days that have ended (2026-11-21: a window reaching past now came back
                # empty or 400), so X is searched over the last ended day: the day itself at its
                # close, yesterday at a wake-up. When X has nothing the ladder goes on to the news.
                if treg is not None:
                    x_until = min(day + timedelta(days=1), datetime.now(timezone.utc).date())
                    for x_provider in X_SEARCH_PROVIDERS:
                        rungs.append((f"x_{x_provider}", lambda xp=x_provider: treg.x_search(
                            query, x_until - timedelta(days=1), x_until, provider=xp, limit=SEARCH_ASK, ranking="Latest")))
            elif treg is not None:
                # Every provider gets the person's query exactly as written, and full text where
                # it has it (owner, 2026-11-09: no query or result is ever shortened).
                rungs.append((provider, lambda p=provider: treg.news_search(
                    p, query, start, day, max_results=SEARCH_ASK, full_text=True)))
        if not rungs:
            return SearchAnswer()
        found = await first_usable(rungs, start, day, min_items=SEARCH_MIN_ITEMS, dated_only=False)
        items = found.search.items if found.search is not None else []
        provider = found.served_by or (items[0].provider if items else None)
        return SearchAnswer(
            results=[treg_item_result(i) for i in items],
            provider=provider,
            cost_usd=round(found.cost_usd, 6),
            rungs_tried=[a.rung for a in found.attempts if not a.usable],
        )

    return search


class ToolRunner:
    """Executes tool calls for one person against the snapshot, within the budgets."""

    def __init__(self, snapshot: ToolSnapshot, persona_code: str) -> None:
        self.snap = snapshot
        self.code = persona_code
        self.calls: list[ToolCallRecord] = []
        self._used: dict[str, int] = {}

    def _budget(self, tool: str) -> int:
        t = self.snap.tools
        if t is None:
            return 0
        if tool == "price_history":
            return t.price_history
        if tool == "web_search":
            return t.web_search.per_day if t.web_search else 0
        return 10  # my_history, read_feed, read_section, open_notebook: free

    async def call(self, tool: str, arguments: dict) -> str:
        async with trace(tool, run_type="tool", inputs=arguments) as span:
            result = await self._call(tool, arguments)
            span.set(outputs=result)
            return result

    async def _call(self, tool: str, arguments: dict) -> str:
        if len(self.calls) >= LOOP_GUARD:
            return self._record(tool, arguments, "refused: answer now", ok=False)
        if tool not in TOOL_NAMES:
            return self._record(tool, arguments, f"refused: unknown tool {tool!r}", ok=False)
        used = self._used.get(tool, 0)
        self._used[tool] = used + 1
        try:
            if tool == "read_section":
                return self._record(tool, arguments, self._read_section(str(arguments.get("name", ""))))
            if tool == "price_history":
                return self._record(tool, arguments, self._price_history(int(arguments.get("days", 14) or 14)))
            if tool == "my_history":
                return self._record(tool, arguments, self._my_history(int(arguments.get("n", 5) or 5)))
            if tool == "read_feed":
                return self._record(tool, arguments, json.dumps(self.snap.feed or [], ensure_ascii=False))
            if tool == "open_notebook":
                return self._record(tool, arguments, self._notebook(str(arguments.get("from_date", "")),
                                                                    str(arguments.get("to_date", ""))))
            return await self._web_search(str(arguments.get("query", "")), arguments)
        except Exception as exc:  # noqa: BLE001 - a tool failure is a string the model reads
            return self._record(tool, arguments, f"error: {str(exc)[:200]}", ok=False)

    def _record(self, tool: str, arguments: dict, result: str, ok: bool = True, **extra: Any) -> str:
        self.calls.append(ToolCallRecord(tool=tool, arguments=dict(arguments), result=result, ok=ok, **extra))
        return result

    def _read_section(self, name: str) -> str:
        if not self.snap.digest:
            return "no paper today"
        text = self.snap.digest.get(name)
        if not text:
            return f"section {name!r} is empty today; sections with text: {', '.join(k for k, v in self.snap.digest.items() if v)}"
        return text

    def _price_history(self, days: int) -> str:
        days = max(2, days)
        window = [p for p in self.snap.prices if p.date <= self.snap.day][-days:]
        closes = [p.close for p in window]
        rsi = latest_rsi([p.close for p in self.snap.prices if p.date <= self.snap.day])
        return json.dumps({
            "days": [{"date": p.date.isoformat(), "close": round(p.close, self.snap.price_decimals), "change_pct": round(p.price_change_pct, 2)} for p in window],
            "rsi_14": round(rsi, 1) if rsi is not None else None,
            "n": len(closes),
        }, ensure_ascii=False)

    def _notebook(self, from_date: str, to_date: str) -> str:
        """My own days between two dates, whole: journal, read, what I did. Days before today only."""
        try:
            start, end = date.fromisoformat(from_date.strip()), date.fromisoformat(to_date.strip())
        except ValueError:
            return "give the dates as YYYY-MM-DD"
        if start > end:
            start, end = end, start
        days = [d for d in sorted(self.snap.my_days, key=lambda d: d.simulation_date)
                if start <= d.simulation_date <= end and d.simulation_date < self.snap.day]
        out = [{
            "date": d.simulation_date.isoformat(), "journal": d.decision.journal, "read": d.decision.read,
            "read_note": d.decision.read_note, "action": d.order.side.value, "usd": round(d.order.usd, 2),
            "price": round(d.order.price, 2), "source": d.decision.order_source, "asleep": d.decision.asleep,
        } for d in days]
        return json.dumps(out or f"nothing in my notebook between {start} and {end}", ensure_ascii=False)

    def _my_history(self, n: int) -> str:
        n = max(1, n)
        close_by_date = {p.date: p.close for p in self.snap.prices}
        trades = [d for d in sorted(self.snap.my_days, key=lambda d: d.simulation_date) if d.order.side.value != "HOLD"][-n:]
        out = []
        for d in trades:
            later = close_by_date.get(date.fromordinal(d.simulation_date.toordinal() + 5))
            out.append({
                "date": d.simulation_date.isoformat(), "side": d.order.side.value, "usd": round(d.order.usd, 2),
                "price": round(d.order.price, 2), "source": d.decision.order_source,
                "price_5d_later": round(later, 2) if later else None,
                "move_5d_pct": round((later - d.order.price) / d.order.price * 100, 2) if later and d.order.price else None,
            })
        return json.dumps(out or "no trades yet", ensure_ascii=False)

    async def _web_search(self, query: str, arguments: dict) -> str:
        if not query.strip():
            return self._record("web_search", arguments, "refused: empty query", ok=False)
        if not self.snap.live:
            stored = self.snap.stored_searches.get(query.strip().lower())
            if stored is None:
                return self._record("web_search", arguments, "unavailable on a replay: this search was not made on the live day", ok=False)
            return self._record("web_search", arguments, json.dumps(stored, ensure_ascii=False), n_results=len(stored))
        if self.snap.searcher is None:
            return self._record("web_search", arguments, "unavailable: no search service configured", ok=False)
        budget = self.snap.tools.web_search if self.snap.tools and self.snap.tools.web_search else None
        topic = budget.topic if budget else "news"
        ladder = budget.ladder() if budget else ["tavily"]
        answer = await self.snap.searcher(query, topic, ladder, self.snap.day)
        kept = label_search_results(answer.results)
        return self._record("web_search", arguments, json.dumps(kept, ensure_ascii=False), n_results=len(kept),
                            cost_usd=answer.cost_usd, provider=answer.provider)


__all__ = [
    "LOOP_GUARD",
    "TOOL_NAMES",
    "SearchAnswer",
    "SearchBudget",
    "ToolCallRecord",
    "ToolRunner",
    "ToolSnapshot",
    "label_search_results",
    "make_searcher",
    "paper_sections",
    "read_section_schema",
    "tool_schemas",
    "treg_item_result",
]
