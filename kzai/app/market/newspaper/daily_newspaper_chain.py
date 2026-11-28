"""Daily newspaper chain: the global edition once a day, a coin's desk when the coin is first asked.

    get_or_create_daily_newspaper(symbol, day)
      ├─ global edition (row GLOBAL, day)    stored?  → read it
      │                                       missing → discovery (2 searches) → editor
      │                                                 → 5 beats → 5 section writers → store
      └─ coin desk (row symbol, day)         stored?  → read it
                                              missing → desk editor (reads the front page)
                                                        → 4 beats + X → 4 section writers → store
      → merge_editions(global, desk): the one paper every reader gets

Every search goes through Treg and is counted: a coin's paper (global + desk) makes at most 15
(``sections.py``). A second coin the same day adds only its desk; a coin asked again reads its
stored desk and searches nothing.

The paper is enrichment, never a dependency: nothing here raises. A section the writers could
not write is stored as None with its pages kept, marked ``distillation_failed``; the next call
writes it again from the stored pages without searching. ``create_if_missing=False`` never
searches: a paper researched today about a past day is hindsight (the no-backfill rule).
"""
from __future__ import annotations

import asyncio
from datetime import date as _date
from datetime import datetime, timezone
from typing import Any

from app.infra.services.tracing import drop_store, traceable
from app.market.assets import asset_for_base
from app.market.models import DailyNewspaper
from app.market.newspaper.editor import write_desk_queries, write_global_queries
from app.market.newspaper.newspaper_response import SourceResult
from app.market.newspaper.search import (
    DESK_BEATS,
    DISCOVERY_BEATS,
    DISCOVERY_QUERIES,
    GLOBAL_BEATS,
    NewspaperSearch,
    prepaid,
    usable,
)
from app.market.newspaper.sections import (
    DESK_SECTIONS,
    GLOBAL_LIMIT,
    GLOBAL_SECTIONS,
    GLOBAL_SYMBOL,
    SEARCH_LIMIT,
    SearchBudget,
    merge_editions,
)
from app.market.newspaper.writer import SectionWriter
from app.market.ports import IMarketStore
from app.shared.logger import get_logger
from app.shared.symbols import symbol_to_asset

logger = get_logger("ai.market.news.daily_newspaper")

DISTILLATION_FAILED_WARNING = "distillation_failed"

# The beats' standing subjects, used when an editor cannot answer.
STANDING_GLOBAL: dict[str, tuple[str, str]] = {
    "macro_economic": ("central banks inflation interest rates bond yields dollar economy", "central banks inflation"),
    "regulatory_political": ("government regulators courts laws markets crypto regulation", "financial regulation"),
    "geopolitical_global": ("war sanctions tariffs China trade energy supply", "geopolitics markets"),
    "markets_equities": ("stock market Nasdaq big tech AI companies earnings", "stock market today"),
    "markets_broad": ("commodities oil gold currencies bonds crypto market", "commodities crypto market"),
}


def standing_desk(coin: dict) -> dict[str, tuple[str, str]]:
    name = coin["name"]
    return {
        "coin_news": (f"{name} {coin['ticker']} news network project", f"{name} news"),
        "market_analysis": (f"{name} ETF flows exchange flows on-chain whales derivatives", f"{name} flows"),
        "technical_trading": (f"{name} price support resistance futures options liquidations", f"{name} price levels"),
        "social_web": (f"{name} traders community sentiment reddit", f"{name} traders"),
    }


def coin_of(symbol: str) -> dict:
    asset = symbol_to_asset(symbol)
    known = asset_for_base(asset)
    return {"symbol": symbol, "ticker": asset, "name": known.display_name if known else asset,
            "keywords": list(known.news_keywords) if known else [asset]}


async def _row(store: IMarketStore, symbol: str, day: _date) -> DailyNewspaper | None:
    try:
        rows = await store.fetch_newspapers(symbol, day, day, editions=False)
    except Exception as exc:  # noqa: BLE001
        logger.warning("newspaper_fetch_failed symbol=%s date=%s: %r", symbol, day, exc)
        return None
    return rows[0] if rows else None


async def _persist(symbol: str, paper: DailyNewspaper, store: IMarketStore) -> bool:
    try:
        await store.upsert_newspapers(symbol, [paper])
    except Exception as exc:  # noqa: BLE001
        logger.warning("newspaper_persist_failed symbol=%s date=%s: %r — paper not stored", symbol, paper.date, exc)
        return False
    return True


async def _write_sections(
    sections: tuple[str, ...], pages: list[SourceResult], day: _date, writer: SectionWriter, coin: dict | None,
) -> tuple[dict[str, str | None], float, list[str]]:
    """Every section at once, each from its own pages. Returns the digest, the writers' cost
    and the sections that could not be written."""
    async def one(section: str):
        mine = [p for p in pages if p.query_category == section and usable(p)]
        try:
            return section, await writer.write(section, day, mine, coin), None
        except Exception as exc:  # noqa: BLE001
            logger.warning("newspaper_section_failed section=%s date=%s: %r", section, day, exc)
            return section, None, str(exc)

    results = await asyncio.gather(*(one(s) for s in sections))
    digest = {s: (w.text if w else None) for s, w, _ in results}
    cost = sum(w.cost_usd for _, w, _ in results if w)
    failed = [s for s, _, err in results if err]
    return digest, cost, failed


def _paper(day: _date, edition: str, coin: dict | None, queries: dict, pages: list[SourceResult], digest: dict,
           failed: list[str], log: list[dict], budget: SearchBudget, costs: dict, warnings: list[str]) -> DailyNewspaper:
    warnings = list(warnings) + [f"{p.source_name} failed: {p.content}" for p in pages if (p.content or "").startswith("[ERROR]")]
    if failed:
        warnings.append(DISTILLATION_FAILED_WARNING)
    payload: dict[str, Any] = {
        "edition": edition, "coin": coin, "report_date": day.isoformat(), "queries": queries,
        "source_results": [p.model_dump(mode="json") for p in pages], "search_log": list(log),
        "searches_used": budget.used, "search_limit": budget.limit, "costs": costs, "failed_sections": failed,
    }
    return DailyNewspaper(
        date=day, generated_at=datetime.now(timezone.utc).replace(tzinfo=None), digest=digest,
        queries={k: {"query": q, "short": s} for k, (q, s) in queries.items()}, payload=payload,
        warnings=warnings, sources_ok=sum(1 for p in pages if usable(p)), sources_total=len(pages),
    )


async def _heal(symbol: str, row: DailyNewspaper, store: IMarketStore, writer: SectionWriter) -> DailyNewspaper:
    """Write again the sections that failed, from the stored pages. No searches."""
    failed = list(row.payload.get("failed_sections") or [])
    if DISTILLATION_FAILED_WARNING not in row.warnings or not failed:
        return row
    pages = [SourceResult(**p) for p in row.payload.get("source_results") or []]
    digest, cost, still = await _write_sections(tuple(failed), pages, row.date, writer, row.payload.get("coin"))
    if len(still) == len(failed):
        return row
    payload = {**row.payload, "failed_sections": still,
               "costs": {**(row.payload.get("costs") or {}), "heal_usd": round(cost, 6)}}
    healed = row.model_copy(update={
        "digest": {**row.digest, **{s: digest[s] for s in failed if s not in still}},
        "payload": payload,
        "warnings": [w for w in row.warnings if w != DISTILLATION_FAILED_WARNING or still],
    })
    await _persist(symbol, healed, store)
    logger.info("newspaper_rewritten symbol=%s date=%s sections=%s", symbol, row.date, [s for s in failed if s not in still])
    return healed


@traceable(run_type="chain", name="global_edition", process_inputs=lambda i: {"day": str(i.get("day")), "create": i.get("create")},
           process_outputs=lambda out: {"stored": out[0] is not None, "searches": out[1],
                                        "sections": [k for k, v in (out[0].digest if out[0] else {}).items() if v]})
async def _global_edition(day: _date, store: IMarketStore, create: bool, search: NewspaperSearch,
                          writer: SectionWriter, editor_model: Any) -> tuple[DailyNewspaper | None, int]:
    """The day's global edition and the searches it took (stored: from its payload)."""
    existing = await _row(store, GLOBAL_SYMBOL, day)
    if existing is not None:
        return await _heal(GLOBAL_SYMBOL, existing, store, writer), int(existing.payload.get("searches_used") or 0)
    if not create:
        return None, 0
    budget = SearchBudget(GLOBAL_LIMIT)
    mark = len(search.log)
    warnings: list[str] = []
    discovery = await search.run(DISCOVERY_BEATS, DISCOVERY_QUERIES, day, budget)
    found = [p for p in discovery if usable(p)]
    queries = dict(STANDING_GLOBAL)
    editor_cost, editor_model_key = 0.0, ""
    if found:
        try:
            answer = await write_global_queries(day, found, model=editor_model)
            queries, editor_cost, editor_model_key = answer.queries, answer.cost_usd, answer.answered_model
        except Exception as exc:  # noqa: BLE001
            warnings.append(f"global editor failed, standing subjects searched: {exc}")
    else:
        warnings.append("discovery found nothing, standing subjects searched")
    pages = await search.run(GLOBAL_BEATS, queries, day, budget)
    all_pages = list(discovery) + list(pages)
    if not any(usable(p) for p in all_pages):
        logger.warning("newspaper_global_all_searches_failed date=%s — nothing stored", day)
        return None, budget.used
    digest, writer_cost, failed = await _write_sections(GLOBAL_SECTIONS, all_pages, day, writer, None)
    paper = _paper(day, "global", None, {**DISCOVERY_QUERIES, **queries}, all_pages, digest, failed, search.log[mark:], budget,
                   {"editor_usd": round(editor_cost, 6), "editor_model": editor_model_key, "writers_usd": round(writer_cost, 6)},
                   warnings)
    await _persist(GLOBAL_SYMBOL, paper, store)
    logger.info("newspaper_global_created date=%s searches=%d/%d sections=%s", day, budget.used, budget.limit,
                [s for s, v in digest.items() if v])
    return paper, budget.used


@traceable(run_type="chain", name="coin_desk", process_inputs=lambda i: {"symbol": i.get("symbol"), "day": str(i.get("day")),
                                                                     "create": i.get("create"), "global_searches": i.get("global_used")},
           process_outputs=lambda out: {"stored": out is not None, "sections": [k for k, v in (out.digest if out else {}).items() if v]})
async def _desk(symbol: str, day: _date, store: IMarketStore, create: bool, global_paper: DailyNewspaper | None,
                global_used: int,
                search: NewspaperSearch, writer: SectionWriter, editor_model: Any) -> DailyNewspaper | None:
    existing = await _row(store, symbol, day)
    if existing is not None:
        return await _heal(symbol, existing, store, writer)
    if not create:
        return None
    coin = coin_of(symbol)
    used = global_used
    budget = SearchBudget(SEARCH_LIMIT - used)
    mark = len(search.log)
    warnings: list[str] = []
    queries = standing_desk(coin)
    editor_cost, editor_model_key = 0.0, ""
    digest = global_paper.digest if global_paper else {}
    try:
        answer = await write_desk_queries(coin, day, digest.get("front_page"), digest.get("markets"), model=editor_model)
        queries, editor_cost, editor_model_key = answer.queries, answer.cost_usd, answer.answered_model
    except Exception as exc:  # noqa: BLE001
        warnings.append(f"desk editor failed, standing subjects searched: {exc}")
    x_paid = budget.take()
    beats, x_page = await asyncio.gather(
        search.run(DESK_BEATS, queries, day, budget),
        search.x(coin["ticker"], day, prepaid(budget) if x_paid else budget),
    )
    pages = list(beats) + [x_page]
    if not any(usable(p) for p in pages):
        logger.warning("newspaper_desk_all_searches_failed symbol=%s date=%s — nothing stored", symbol, day)
        return None
    digest, writer_cost, failed = await _write_sections(DESK_SECTIONS, pages, day, writer, coin)
    paper = _paper(day, "desk", coin, queries, pages, digest, failed, search.log[mark:], budget,
                   {"editor_usd": round(editor_cost, 6), "editor_model": editor_model_key, "writers_usd": round(writer_cost, 6)},
                   warnings)
    await _persist(symbol, paper, store)
    logger.info("newspaper_desk_created symbol=%s date=%s searches=%d (+%d global) sections=%s", symbol, day,
                budget.used, used, [s for s, v in digest.items() if v])
    return paper


def _paper_summary(paper):
    if paper is None:
        return {"paper": None}
    return {"date": paper.date.isoformat(), "sources_ok": paper.sources_ok, "sources_total": paper.sources_total,
            "sections_present": sorted(k for k, v in (paper.digest or {}).items() if v), "warnings": list(paper.warnings)}


@traceable(run_type="chain", name="daily_newspaper", tags=["newspaper"], process_inputs=drop_store,
           process_outputs=_paper_summary)
async def get_or_create_daily_newspaper(
    symbol: str,
    target_date: _date,
    store: IMarketStore,
    create_if_missing: bool = True,
    search: NewspaperSearch | None = None,
    writer: SectionWriter | None = None,
    editor_model: Any = None,
) -> DailyNewspaper | None:
    """The day's paper for ``symbol`` (global edition + the coin's desk), created and stored
    where missing when allowed. Never raises. Callers allow creation only for the day whose
    bar just closed (``app/market/calendar.py`` ``settled_day``)."""
    try:
        writer = writer or SectionWriter()
        global_paper, global_used = await _global_edition(target_date, store, create_if_missing, search or NewspaperSearch(),
                                             writer, editor_model)
        if symbol == GLOBAL_SYMBOL:
            return global_paper
        desk = await _desk(symbol, target_date, store, create_if_missing, global_paper, global_used,
                           search or NewspaperSearch(),
                           writer, editor_model)
        return merge_editions(global_paper, desk)
    except Exception as exc:  # noqa: BLE001 - the paper is enrichment
        logger.warning("newspaper_failed symbol=%s date=%s: %r", symbol, target_date, exc)
        return None


__all__ = ["DISTILLATION_FAILED_WARNING", "STANDING_GLOBAL", "coin_of", "get_or_create_daily_newspaper", "standing_desk"]
