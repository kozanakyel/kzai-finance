"""The paper's two editions, its nine sections and the search budget (pure).

Since 2026-11-09 a day's paper has two parts, stored as separate ``daily_newspapers`` rows:

* the **global edition** (``symbol = GLOBAL``), made once a day and shared by every coin:
  front page, macro, politics and regulation, geopolitics, markets;
* a **coin desk** per coin (``symbol = BTCUSDT``, ``STRKUSDT`` ...), made when that coin is
  first asked for that day: the coin's news, flows and on-chain, technical, social.

A reader always gets one paper: ``merge_editions`` puts the global edition's sections first
and the desk's after them. Papers stored before the split have only a coin row with the six
old sections; they merge to themselves.

Search budget (owner, 2026-11-09): a coin's paper, its global edition plus its desk, makes at
most 15 searches. The global edition plans 7 and the desk 5; the rest is room for fallbacks.
The global edition may use up to 10 so a desk always has its five planned searches.
"""
from __future__ import annotations

from typing import Iterable

from app.market.models import DailyNewspaper, NewspaperHeadline

GLOBAL_SYMBOL = "GLOBAL"

GLOBAL_SECTIONS: tuple[str, ...] = (
    "front_page",
    "macro_economic",
    "regulatory_political",
    "geopolitical_global",
    "markets",
)
DESK_SECTIONS: tuple[str, ...] = (
    "coin_news",
    "market_analysis",
    "technical_trading",
    "social_pulse",
)
PAPER_SECTIONS: tuple[str, ...] = GLOBAL_SECTIONS + DESK_SECTIONS

SEARCH_LIMIT = 15           # a coin's paper: global edition + its desk
DESK_PLANNED = 5            # coin news, flows, technical, X, social web
GLOBAL_LIMIT = SEARCH_LIMIT - DESK_PLANNED


class SearchBudget:
    """Counts searches; ``take`` refuses once the limit would be passed."""

    def __init__(self, limit: int) -> None:
        self.limit = max(0, int(limit))
        self.used = 0

    def take(self, n: int = 1) -> bool:
        if self.used + n > self.limit:
            return False
        self.used += n
        return True

    @property
    def left(self) -> int:
        return self.limit - self.used


def merge_editions(global_paper: DailyNewspaper | None, desk: DailyNewspaper | None) -> DailyNewspaper | None:
    """One paper for a reader: the global edition's sections, then the desk's.

    Either part may be missing (a day before the split has no global edition; a coin nobody
    asked for that day has no desk). Counts and warnings add up; the raw payloads stay apart
    under ``payload["global"]`` and the desk's own keys."""
    if global_paper is None:
        return desk
    if desk is None:
        return global_paper
    digest = {**global_paper.digest, **desk.digest}
    return desk.model_copy(update={
        "digest": digest,
        "queries": {"global": global_paper.queries, "desk": desk.queries},
        "payload": {**desk.payload, "global": global_paper.payload},
        "warnings": list(global_paper.warnings) + list(desk.warnings),
        "sources_ok": global_paper.sources_ok + desk.sources_ok,
        "sources_total": global_paper.sources_total + desk.sources_total,
    })


def merge_rows(symbol: str, desks: list[DailyNewspaper], globals_: list[DailyNewspaper]) -> list[DailyNewspaper]:
    """Day-by-day merge of a coin's desk rows with the global rows over the same range."""
    if symbol == GLOBAL_SYMBOL:
        return list(globals_)
    by_day_global = {p.date: p for p in globals_}
    by_day_desk = {p.date: p for p in desks}
    days = sorted(set(by_day_global) | set(by_day_desk))
    out = [merge_editions(by_day_global.get(d), by_day_desk.get(d)) for d in days]
    return [p for p in out if p is not None]


def headlines_view(rows: Iterable[NewspaperHeadline], symbol: str) -> dict[str, dict[str, str | None] | None] | None:
    """The API shape: section → ``{headline, deck}`` or ``None``; the global edition's sections
    first, then the coin's desk. ``rows`` are the current papers' rows; the newest row per
    section wins. ``None`` when the day has no headlines at all."""
    newest: dict[tuple[str, str], NewspaperHeadline] = {}
    for r in sorted(rows, key=lambda r: r.generated_at):
        if r.symbol in (GLOBAL_SYMBOL, symbol):
            newest[(r.symbol, r.section)] = r
    if not newest:
        return None
    out: dict[str, dict[str, str | None] | None] = {}
    for edition in ((GLOBAL_SYMBOL,) if symbol == GLOBAL_SYMBOL else (GLOBAL_SYMBOL, symbol)):
        mine = [(section, r) for (sym, section), r in newest.items() if sym == edition]
        # the paper's own order (front page first), then any section it does not know
        mine.sort(key=lambda item: PAPER_SECTIONS.index(item[0]) if item[0] in PAPER_SECTIONS else len(PAPER_SECTIONS))
        for section, r in mine:
            out[section] = {"headline": r.headline, "deck": r.deck} if r.headline else None
    return out


__all__ = [
    "DESK_PLANNED", "DESK_SECTIONS", "GLOBAL_LIMIT", "GLOBAL_SECTIONS", "GLOBAL_SYMBOL",
    "PAPER_SECTIONS", "SEARCH_LIMIT", "SearchBudget", "headlines_view", "merge_editions", "merge_rows",
]
