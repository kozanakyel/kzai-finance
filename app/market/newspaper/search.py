"""The paper's searches: every one goes through Treg, every one feeds one section.

A *beat* is one planned search: which section it feeds and the Treg providers it tries, in
order. The first provider is the plan; the others are its fallbacks. Every provider call is
one search and is taken from the paper's ``SearchBudget`` (at most 15 for a coin's paper,
``sections.py``); when the budget is spent the beat keeps what it has. Providers: Tavily,
TinyFish, Keenable, Exa and Perplexity search through Treg, and X through TikHub or AnyAPI.
No Claude or Anthropic web search (owner, 2026-11-09).

Each search asks for ten results with their full text where the provider has it (Tavily
``raw_content``, TinyFish fetch, Exa text; Keenable gives up to 10,000-character snippets,
Perplexity snippets). Perplexity is called directly with our key and a publication-date filter
(``app/infra/services/perplexity_search.py``): Treg's Perplexity row takes no date filter.

Every result a search returns is kept (owner, 2026-11-09): each carries its publication date,
or "date unknown"; the beat's own days come first, older and undated after them. A search
counts as empty only when it failed or returned nothing.
"""
from __future__ import annotations

import asyncio
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone

from app.infra.services.perplexity_search import perplexity_search
from app.infra.services.tracing import traceable
from app.infra.services.treg_service import TregItem, TregSearch, TregService
from app.market.assets import asset_for_base
from app.market.newspaper.newspaper_response import SourceResult
from app.market.newspaper.sections import SearchBudget
from app.shared.logger import get_logger

logger = get_logger("app.market.newspaper.search")

RESULTS_PER_SEARCH = 10
X_MIN_FAVES = 100
X_PROVIDERS = ("tikhub", "anyapi")


@dataclass(frozen=True)
class Beat:
    key: str                         # the query's name in the editor's output
    section: str                     # the section it feeds
    providers: tuple[str, ...]       # Treg news providers, plan first, then fallbacks
    window_days: int = 2             # the report day and the days before it, inclusive


# Global edition: two discovery searches with fixed queries, then the editor's five.
DISCOVERY_BEATS: tuple[Beat, ...] = (
    Beat("discovery_world", "front_page", ("perplexity", "exa", "keenable"), 1),
    Beat("discovery_headlines", "front_page", ("tavily", "tinyfish", "exa"), 1),
)
DISCOVERY_QUERIES: dict[str, tuple[str, str]] = {   # key: (query, short query)
    "discovery_world": ("most important world news today: economy, markets, politics, technology, conflicts",
                        "top world news today"),
    "discovery_headlines": ("top business and financial markets headlines today: stocks, big tech, AI, "
                            "central banks, commodities, crypto", "markets headlines today"),
}
GLOBAL_BEATS: tuple[Beat, ...] = (
    Beat("macro_economic", "macro_economic", ("tavily", "exa", "keenable")),
    Beat("regulatory_political", "regulatory_political", ("keenable", "tavily", "exa"), 7),
    Beat("geopolitical_global", "geopolitical_global", ("exa", "tavily", "keenable")),
    Beat("markets_equities", "markets", ("tavily", "exa", "tinyfish")),
    Beat("markets_broad", "markets", ("tinyfish", "keenable", "tavily")),
)
# Coin desk: the editor's four, plus the X page built from the coin's registry terms.
DESK_BEATS: tuple[Beat, ...] = (
    Beat("coin_news", "coin_news", ("tavily", "exa", "keenable")),
    Beat("market_analysis", "market_analysis", ("exa", "tavily", "keenable")),
    Beat("technical_trading", "technical_trading", ("keenable", "tavily", "exa")),
    Beat("social_web", "social_pulse", ("perplexity", "tavily", "keenable")),
)


def window(report_date: date, days: int) -> tuple[date, date]:
    return report_date - timedelta(days=max(1, days) - 1), report_date


def usable(result: SourceResult) -> bool:
    content = (result.content or "").strip()
    return bool(content) and not content.startswith("[ERROR]") and content != "No results found." and len(content) >= 200


def ordered(items: list[TregItem], start: date, end: date) -> list[TregItem]:
    """Every item once (by URL): the window's days first, newest first; then other dated items,
    newest first; then the undated ones in the provider's order."""
    seen: dict[str, TregItem] = {}
    for item in items:
        key = item.url.rstrip("/") or item.title
        if key and key not in seen:
            seen[key] = item
    inside = [i for i in seen.values() if i.published_in(start, end)]
    other = [i for i in seen.values() if i.published_at is not None and not i.published_in(start, end)]
    undated = [i for i in seen.values() if i.published_at is None]

    def newest(i: TregItem):
        return i.published_at

    return sorted(inside, key=newest, reverse=True) + sorted(other, key=newest, reverse=True) + undated


def published(item: TregItem) -> str:
    return item.published_at.isoformat() if item.published_at else "date unknown"


def news_page(provider: str, category: str, query: str, found: TregSearch, start: date, end: date) -> SourceResult:
    """Every article returned, each with its date ("date unknown" when it has none) and whole text."""
    items = ordered(found.items, start, end)
    raw = {"provider": provider, "n_results": len(items),
           "n_in_window": sum(1 for i in items if i.published_in(start, end)),
           "status": found.call.status_code, "cost_usd": round(found.call.cost_usd, 6),
           "window": [start.isoformat(), end.isoformat()]}
    if not found.ok and not items:
        return SourceResult(source_name=provider, query_category=category, query=query, raw_data=raw,
                            content=f"[ERROR] {provider}: {found.call.status_code} {found.call.error}")
    if not items:
        return SourceResult(source_name=provider, query_category=category, query=query, raw_data=raw,
                            content="No results found.")
    parts: list[str] = []
    for item in items:
        parts += [f"--- {item.title} ---", f"URL: {item.url}", f"Published: {published(item)}",
                  item.text or item.snippet, ""]
    return SourceResult(source_name=provider, query_category=category, query=query, content="\n".join(parts), raw_data=raw)


def x_page(posts: list[TregItem]) -> str:
    parts: list[str] = []
    for post in posts:
        m = post.metrics
        when = post.published_at.strftime("%Y-%m-%d %H:%M UTC") if post.published_at else "date unknown"
        parts += [f"--- @{post.author} · {m.get('followers', 0)} followers · {m.get('likes', 0)} likes "
                  f"· {m.get('reposts', 0)} reposts · {when} ---", " ".join(post.snippet.split()), f"URL: {post.url}", ""]
    return "\n".join(parts)


class NewspaperSearch:
    """Runs beats over Treg. One instance per paper; ``log`` records every search made."""

    def __init__(self, treg: TregService | None = None, perplexity=None) -> None:
        self.treg = treg or TregService()
        self.perplexity = perplexity or perplexity_search   # (query, start, end, max_results) -> TregSearch
        self.log: list[dict] = []

    # The trace keeps the whole page the section's writer reads (every article with its date and
    # text), so a search can be checked from Langfuse alone.
    @traceable(run_type="tool", name="newspaper_search", process_inputs=lambda i: {k: i.get(k) for k in ("provider", "query", "short", "category")},
               process_outputs=lambda r: {"provider": r.source_name, "usable": usable(r),
                                          "search": r.raw_data if isinstance(r.raw_data, dict) else None, "page": r.content})
    async def _news(self, provider: str, query: str, short: str, category: str, start: date, end: date) -> SourceResult:
        q = (short or query) if provider == "tinyfish" else query
        try:
            if provider == "perplexity":
                found = await self.perplexity(q, start, end, RESULTS_PER_SEARCH)
            else:
                found = await self.treg.news_search(provider, q, start, end, max_results=RESULTS_PER_SEARCH, full_text=True)  # type: ignore[arg-type]
            result = news_page(provider, category, q, found, start, end)
        except Exception as exc:  # noqa: BLE001 - a search never sinks the paper
            result = SourceResult(source_name=provider, query_category=category, query=q, content=f"[ERROR] {provider}: {exc}")
        self.log.append({"section": category, "provider": provider, "query": q,
                         "ok": usable(result), "n": (result.raw_data or {}).get("n_results", 0) if isinstance(result.raw_data, dict) else 0})
        return result

    @traceable(run_type="chain", name="newspaper_beat", process_inputs=lambda i: {"beat": i["beat"].key, "section": i["beat"].section,
                                                                              "query": i.get("query"), "providers": list(i["beat"].providers)},
               process_outputs=lambda r: {"served_by": r.source_name, "fell_through": r.rungs_tried, "usable": usable(r)})
    async def beat(self, beat: Beat, query: str, short: str, report_date: date, budget: SearchBudget) -> SourceResult:
        """The plan's provider first; on an unusable page the next one, while the budget lasts.
        The pages that failed are named at the top of the one kept."""
        start, end = window(report_date, beat.window_days)
        failed: list[SourceResult] = []
        for provider in beat.providers:
            if not budget.take():
                logger.warning({"message": "newspaper_budget_spent", "beat": beat.key, "provider": provider})
                break
            result = await self._news(provider, query, short, beat.section, start, end)
            if usable(result):
                if failed:
                    notes = [f"[{f.source_name} unusable: {f.content}]" for f in failed]
                    result.content = "\n".join(notes) + "\n" + (result.content or "")
                    result.rungs_tried = [f.source_name or "" for f in failed]
                return result
            logger.warning({"message": "newspaper_fallback", "beat": beat.key, "provider": provider})
            failed.append(result)
        if not failed:
            return SourceResult(source_name="budget", query_category=beat.section, query=query,
                                content="[ERROR] search budget spent before this search")
        best = max(failed, key=lambda r: len(r.content or ""))
        best.rungs_tried = [f.source_name or "" for f in failed if f is not best]
        return best

    @traceable(run_type="tool", name="newspaper_x", process_inputs=lambda i: {"asset": i.get("asset"), "day": str(i.get("report_date"))},
               process_outputs=lambda r: {"served_by": r.source_name, "usable": usable(r), "query": r.query,
                                          "search": r.raw_data if isinstance(r.raw_data, dict) else None, "page": r.content})
    async def x(self, asset: str, report_date: date, budget: SearchBudget) -> SourceResult:
        """The day's top X posts about the coin (registry terms), TikHub first, then AnyAPI."""
        known = asset_for_base(asset)
        terms = known.x_terms if known else f"{asset.lower()} OR ${asset.upper()}"
        query = f"({terms}) lang:en min_faves:{X_MIN_FAVES} -giveaway"
        tried: list[str] = []
        for provider in X_PROVIDERS:
            if not budget.take():
                break
            try:
                found = await self.treg.x_search(query, report_date, report_date + timedelta(days=1),
                                                 provider=provider, ranking="Top")  # type: ignore[arg-type]
            except Exception as exc:  # noqa: BLE001
                logger.warning({"message": "newspaper_search_failed", "tool": f"x_{provider}", "error": str(exc)})
                self.log.append({"section": "social_pulse", "provider": f"x_{provider}", "query": query, "ok": False, "n": 0})
                tried.append(provider)
                continue
            # Every post returned is kept; the query itself asks X for the report day only.
            posts = sorted(found.items, key=lambda i: i.metrics.get("likes", 0), reverse=True)
            ok = found.ok and bool(posts)
            self.log.append({"section": "social_pulse", "provider": f"x_{provider}", "query": query, "ok": ok, "n": len(posts)})
            if ok:
                return SourceResult(source_name=f"x_{provider}", query_category="social_pulse", query=query,
                                    content=x_page(posts), rungs_tried=tried,
                                    raw_data={"n_results": len(posts), "cost_usd": round(found.call.cost_usd, 6)})
            tried.append(provider)
        return SourceResult(source_name="x_social", query_category="social_pulse", query=query, rungs_tried=tried,
                            content=f"[ERROR] x_social: no posts for {report_date} from {', '.join(tried) or 'no provider'}")

    async def run(self, beats: tuple[Beat, ...], queries: dict[str, tuple[str, str]], report_date: date,
                  budget: SearchBudget) -> list[SourceResult]:
        """Every beat at once. Planned searches are taken from the budget before any fallback,
        so a failure early in one beat never starves another beat's plan."""
        planned = [b for b in beats if b.key in queries]
        planned = planned[: max(0, budget.left)]
        budget.take(len(planned))
        return list(await asyncio.gather(*[
            self.beat(b, queries[b.key][0], queries[b.key][1], report_date, prepaid(budget)) for b in planned
        ]))


class _Prepaid(SearchBudget):
    """A beat whose planned search is already taken from the shared budget: the first
    ``take`` is free, every fallback after it draws on the shared budget."""

    def __init__(self, shared: SearchBudget) -> None:
        super().__init__(0)
        self.shared = shared
        self.first = True

    def take(self, n: int = 1) -> bool:
        if self.first:
            self.first = False
            return True
        return self.shared.take(n)

    @property
    def left(self) -> int:
        return self.shared.left


def prepaid(shared: SearchBudget) -> SearchBudget:
    return _Prepaid(shared)


def report_day(report_date: str | date | None) -> date:
    if isinstance(report_date, date):
        return report_date
    return date.fromisoformat(report_date) if report_date else datetime.now(timezone.utc).date()


__all__ = [
    "DESK_BEATS", "DISCOVERY_BEATS", "DISCOVERY_QUERIES", "GLOBAL_BEATS", "Beat", "NewspaperSearch",
    "news_page", "ordered", "prepaid", "published", "report_day", "usable", "window", "x_page",
]
