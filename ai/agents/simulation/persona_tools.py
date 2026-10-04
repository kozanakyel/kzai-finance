"""Read-only tools a judging person may call (plan 019 stage 4).

Every tool reads a snapshot loaded before the model turn starts, so no database session
and no network call happens inside the tool loop except the one explicitly allowed:
``web_search`` (Tavily) on a live run. A tool never moves money and never speaks: posts
and messages are fields of the final answer, and the order still goes through the
validator and the ledger.

* ``read_section(name)``   full text of a paper section the person only saw as a headline
                           (or does not subscribe to). Stored paper, zero cost.
* ``price_history(days)``  daily closes and changes for up to 30 days, RSI(14) at the end.
* ``my_history(n)``        my last n trades and where the price was five days later.
* ``read_feed()``          posts from the people I follow, messages to me (stage 5).
* ``web_search(query)``    Tavily news search, five results, only items published before
                           the day's close. Live only: a replay re-reads the stored results
                           of that day and never searches (``ReplayToolSnapshot``).

Budgets: a person's ``tools`` block (``core.domain.persona_home.Tools``) caps each tool per
day; ``MAX_TOOL_CALLS`` caps the loop; ``CROWD_SEARCH_CAP_PER_DAY`` caps searches across
the crowd. A call over budget returns a refusal string the model can read, never raises.
"""
from __future__ import annotations

import asyncio
import json
from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Any, Awaitable, Callable, Optional

from core.analytics import latest_rsi
from core.domain.crowd import PersonaDayRecord, PersonaToolCall
from core.domain.entities import DailyPrice
from core.domain.persona_home import Tools

MAX_TOOL_CALLS = 4
CROWD_SEARCH_CAP_PER_DAY = 25
SEARCH_RESULTS = 5
MAX_SECTION_CHARS = 3000
TOOL_NAMES: tuple[str, ...] = ("read_section", "price_history", "my_history", "read_feed", "web_search")


ToolCallRecord = PersonaToolCall   # the stored row; run / persona / day are filled in by the chain


def tool_schemas(tools: Tools | None, has_feed: bool) -> list[dict]:
    """OpenAI-style function schemas for the tools this person holds today."""
    if tools is None:
        return []
    schemas = []
    if tools.read_section > 0:
        schemas.append({"type": "function", "function": {
            "name": "read_section", "description": "Read the full text of one newspaper section you only saw as a headline or did not subscribe to.",
            "parameters": {"type": "object", "properties": {"name": {"type": "string", "description": "section name, e.g. macro_economic"}}, "required": ["name"]}}})
    if tools.price_history > 0:
        schemas.append({"type": "function", "function": {
            "name": "price_history", "description": "Daily closes and percent changes for the last N days (max 30), RSI(14) at the end.",
            "parameters": {"type": "object", "properties": {"days": {"type": "integer", "minimum": 2, "maximum": 30}}, "required": ["days"]}}})
    schemas.append({"type": "function", "function": {
        "name": "my_history", "description": "Your last N trades and where the price was five days after each.",
        "parameters": {"type": "object", "properties": {"n": {"type": "integer", "minimum": 1, "maximum": 10}}, "required": ["n"]}}})
    if has_feed:
        schemas.append({"type": "function", "function": {
            "name": "read_feed", "description": "Posts from the people you follow and messages addressed to you.",
            "parameters": {"type": "object", "properties": {}}}})
    if tools.web_search is not None and tools.web_search.per_day > 0:
        schemas.append({"type": "function", "function": {
            "name": "web_search", "description": "Search the news. Five results published before today's close; nothing newer exists for you.",
            "parameters": {"type": "object", "properties": {"query": {"type": "string"}}, "required": ["query"]}}})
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
    searcher: Optional[Callable[[str, str], Awaitable[list[dict]]]] = None   # (query, topic) -> raw results
    stored_searches: dict[str, list[dict]] = field(default_factory=dict)       # replay: query -> results
    search_budget: Optional["SearchBudget"] = None


class SearchBudget:
    """The crowd-wide cap on live searches, shared by every person of a day."""

    def __init__(self, cap: int = CROWD_SEARCH_CAP_PER_DAY) -> None:
        self.cap = cap
        self.used = 0
        self._lock = asyncio.Lock()

    async def take(self) -> bool:
        async with self._lock:
            if self.used >= self.cap:
                return False
            self.used += 1
            return True


def _published_before_close(item: dict, day: date) -> bool | None:
    """True / False by the item's published date; None when it has none."""
    raw = item.get("published_date") or item.get("published") or item.get("date")
    if not raw:
        return None
    try:
        when = datetime.fromisoformat(str(raw).replace("Z", "+00:00"))
    except ValueError:
        return None
    return when.date() <= day


def filter_search_results(results: list[dict], day: date) -> tuple[list[dict], int]:
    """Keep results published on or before ``day``; an undated result is dropped too,
    because a replay cannot prove it was not written after the close."""
    kept, dropped = [], 0
    for item in results:
        if _published_before_close(item, day):
            kept.append({
                "title": str(item.get("title", ""))[:200], "url": str(item.get("url", "")),
                "published_date": str(item.get("published_date") or item.get("published") or item.get("date")),
                "snippet": str(item.get("content") or item.get("snippet") or "")[:500],
            })
        else:
            dropped += 1
    return kept[:SEARCH_RESULTS], dropped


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
        if tool == "read_section":
            return t.read_section
        if tool == "price_history":
            return t.price_history
        if tool == "web_search":
            return t.web_search.per_day if t.web_search else 0
        return 10  # my_history, read_feed: free

    async def call(self, tool: str, arguments: dict) -> str:
        if len(self.calls) >= MAX_TOOL_CALLS:
            return self._record(tool, arguments, f"refused: you have used your {MAX_TOOL_CALLS} tool calls for today; answer now", ok=False)
        if tool not in TOOL_NAMES:
            return self._record(tool, arguments, f"refused: unknown tool {tool!r}", ok=False)
        used = self._used.get(tool, 0)
        if used >= self._budget(tool):
            return self._record(tool, arguments, f"refused: no {tool} budget left today", ok=False)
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
            return await self._web_search(str(arguments.get("query", "")), arguments)
        except Exception as exc:  # noqa: BLE001 - a tool failure is a string the model reads
            return self._record(tool, arguments, f"error: {str(exc)[:200]}", ok=False)

    def _record(self, tool: str, arguments: dict, result: str, ok: bool = True, **extra: Any) -> str:
        self.calls.append(ToolCallRecord(tool=tool, arguments=dict(arguments), result=result[:6000], ok=ok, **extra))
        return result[:6000]

    def _read_section(self, name: str) -> str:
        if not self.snap.digest:
            return "no paper today"
        text = self.snap.digest.get(name)
        if not text:
            return f"section {name!r} is empty today; sections with text: {', '.join(k for k, v in self.snap.digest.items() if v)}"
        return text[:MAX_SECTION_CHARS]

    def _price_history(self, days: int) -> str:
        days = max(2, min(30, days))
        window = [p for p in self.snap.prices if p.date <= self.snap.day][-days:]
        closes = [p.close for p in window]
        rsi = latest_rsi([p.close for p in self.snap.prices if p.date <= self.snap.day])
        return json.dumps({
            "days": [{"date": p.date.isoformat(), "close": round(p.close, 2), "change_pct": round(p.price_change_pct, 2)} for p in window],
            "rsi_14": round(rsi, 1) if rsi is not None else None,
            "n": len(closes),
        }, ensure_ascii=False)

    def _my_history(self, n: int) -> str:
        n = max(1, min(10, n))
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
        if self.snap.search_budget is not None and not await self.snap.search_budget.take():
            return self._record("web_search", arguments, "refused: the crowd's search budget for today is spent", ok=False)
        topic = self.snap.tools.web_search.topic if self.snap.tools and self.snap.tools.web_search else "news"
        raw = await self.snap.searcher(query, topic)
        kept, dropped = filter_search_results(raw, self.snap.day)
        return self._record("web_search", arguments, json.dumps(kept, ensure_ascii=False), n_results=len(kept),
                            n_dropped_after_close=dropped, cost_usd=0.008)


__all__ = [
    "CROWD_SEARCH_CAP_PER_DAY",
    "MAX_TOOL_CALLS",
    "SEARCH_RESULTS",
    "TOOL_NAMES",
    "SearchBudget",
    "ToolCallRecord",
    "ToolRunner",
    "ToolSnapshot",
    "filter_search_results",
    "tool_schemas",
]
