"""Daily newspaper chain — cache-first create/fetch of the day's paper (plan 014).

The newspaper is ENRICHMENT for the simulation, never a dependency: every path
out of this module is contained, and a total failure simply hands the caller
``None`` so the simulation runs on the existing news+sentiment channels with
``newspaper_digest: null`` in its context.

Degradation ladder (see docs/plans/014-daily-newspaper.md §5):
  0  all sources + distillation ok      → full row stored
  1  some sources fail                  → survivors distilled, warnings recorded
  1b distillation fails, sources stored → row persisted with all-None digest and
     a ``distillation_failed`` marker; the NEXT call re-distills from the stored
     payload — no new searches, ~$0.005
  2  query-gen dies / all sources fail  → nothing persisted, returns None

Cache-first is what makes the 04:17 retry cron self-healing AND free: it finds
the 03:17 row instead of paying for six searches twice, and both attempts read
the identical paper — reproducible inputs into a scored, append-only record.
"""
from __future__ import annotations

from datetime import date as _date
from datetime import datetime

from core.domain.entities import DailyNewspaper
from core.domain.repositories import IDataStore
from infra.libs.logger import get_logger
from infra.libs.tracing import drop_store, traceable
from utils.symbols import symbol_to_asset

logger = get_logger("ai.chains.daily_newspaper")

# Warning marker that flags a stored row as raw-only (digest all None because the
# distillation call failed). Its presence is what triggers the 1b heal path.
DISTILLATION_FAILED_WARNING = "distillation_failed"


def _ok_sources(source_results: list[dict]) -> list[dict]:
    """Source dicts whose content survived (NewspaperAgent marks failures inline)."""
    ok: list[dict] = []
    for sr in source_results:
        content = sr.get("content") or ""
        if content and not content.startswith("[ERROR]"):
            ok.append(
                {
                    "category": sr.get("query_category") or "unknown",
                    "source_name": sr.get("source_name") or "unknown",
                    "content": content,
                }
            )
    return ok


async def _distill(
    asset: str,
    report_date: _date,
    sources: list[dict],
    digest_service,
) -> dict[str, str | None] | None:
    """Run the distillation call. Returns the digest dict, or None on failure."""
    from ai.prompts.crypto.newspaper_digest_prompt import build_newspaper_digest_prompt

    try:
        prompt = build_newspaper_digest_prompt(asset, report_date.isoformat(), sources)
        digest = await digest_service.execute(prompt)
        return digest.model_dump()
    except Exception as exc:
        logger.warning("newspaper_distillation_failed asset=%s date=%s: %r", asset, report_date, exc)
        return None


def _empty_digest() -> dict[str, None]:
    from ai.schemas.crypto.newspaper_digest import NEWSPAPER_THEMES

    return {theme: None for theme in NEWSPAPER_THEMES}


async def _persist(
    symbol: str,
    paper: DailyNewspaper,
    store: IDataStore,
) -> bool:
    """Upsert the row. A failed write warns and returns False — the caller keeps
    the in-memory paper it already paid for; the retry cron may recreate it."""
    try:
        await store.upsert_newspapers(symbol, [paper])
    except Exception as exc:
        logger.warning(
            "newspaper_persist_failed symbol=%s date=%s: %r — paper not stored",
            symbol, paper.date, exc,
        )
        return False
    return True


def _paper_summary(paper):
    if paper is None:
        return {"paper": None}
    return {
        "date": paper.date.isoformat(), "sources_ok": paper.sources_ok, "sources_total": paper.sources_total,
        "sections_present": sorted(k for k, v in (paper.digest or {}).items() if v),
        "warnings": list(paper.warnings),
    }


@traceable(run_type="chain", name="daily_newspaper", tags=["newspaper"], process_inputs=drop_store,
           process_outputs=_paper_summary)
async def get_or_create_daily_newspaper(
    symbol: str,
    target_date: _date,
    store: IDataStore,
    create_if_missing: bool = True,
    newspaper_agent=None,
    digest_service=None,
) -> DailyNewspaper | None:
    """Return the day's paper, creating (and persisting) it when allowed. Never raises.

    ``create_if_missing=False`` is the read-only mode: past dates and report
    re-runs must never trigger live web searches — a paper researched today about
    a past date is hindsight, the exact leak the no-backfill rule exists to stop.
    Callers enforce ``create_if_missing=(target_date == settled_day())`` — the day whose
    bar just closed (``core/crowd/calendar.py``).
    """
    # ── Cache first ──────────────────────────────────────────────────────────
    try:
        rows = await store.fetch_newspapers(symbol, target_date, target_date)
    except Exception as exc:
        logger.warning("newspaper_fetch_failed symbol=%s date=%s: %r", symbol, target_date, exc)
        rows = []
    existing = rows[0] if rows else None

    if existing is not None:
        if DISTILLATION_FAILED_WARNING not in existing.warnings:
            return existing
        # 1b heal: raw sources were stored, only the digest is missing.
        sources = _ok_sources(existing.payload.get("source_results") or [])
        if not sources:
            return existing
        if digest_service is None:
            from ai.services.crypto.newspaper_digest_service import NewspaperDigestService

            digest_service = NewspaperDigestService()
        asset = existing.payload.get("asset") or symbol_to_asset(symbol)
        digest = await _distill(asset, target_date, sources, digest_service)
        if digest is None:
            return existing  # still raw-only; a later call tries again
        healed = existing.model_copy(
            update={
                "digest": digest,
                "warnings": [w for w in existing.warnings if w != DISTILLATION_FAILED_WARNING],
            }
        )
        await _persist(symbol, healed, store)
        logger.info("newspaper_redistilled symbol=%s date=%s", symbol, target_date)
        return healed

    if not create_if_missing:
        return None

    # ── Create: 1 query-gen call + 6 parallel searches ───────────────────────
    if newspaper_agent is None:
        from ai.agents.newspaper_agent import NewspaperAgent

        newspaper_agent = NewspaperAgent()
    try:
        result = await newspaper_agent.run(symbol, report_date=target_date.isoformat())
    except Exception as exc:
        logger.warning("newspaper_creation_failed symbol=%s date=%s: %r", symbol, target_date, exc)
        return None

    payload = result.model_dump(mode="json")
    sources = _ok_sources(payload.get("source_results") or [])
    sources_total = len(payload.get("source_results") or [])
    if not sources:
        logger.warning(
            "newspaper_all_sources_failed symbol=%s date=%s (%d attempted) — nothing persisted",
            symbol, target_date, sources_total,
        )
        return None

    # ── Distill the survivors ────────────────────────────────────────────────
    if digest_service is None:
        from ai.services.crypto.newspaper_digest_service import NewspaperDigestService

        digest_service = NewspaperDigestService()
    asset = payload.get("asset") or symbol_to_asset(symbol)
    digest = await _distill(asset, target_date, sources, digest_service)

    warnings = list(result.warnings)
    if digest is None:
        digest = _empty_digest()
        warnings.append(DISTILLATION_FAILED_WARNING)

    paper = DailyNewspaper(
        date=target_date,
        generated_at=datetime.utcnow(),
        digest=digest,
        queries=payload.get("queries") or {},
        payload=payload,
        warnings=warnings,
        sources_ok=len(sources),
        sources_total=sources_total,
    )
    persisted = await _persist(symbol, paper, store)
    logger.info(
        "newspaper_created symbol=%s date=%s sources=%d/%d distilled=%s persisted=%s",
        symbol, target_date, len(sources), sources_total,
        DISTILLATION_FAILED_WARNING not in warnings, persisted,
    )
    return paper


def digest_or_none(paper: DailyNewspaper | None) -> dict[str, str | None] | None:
    """The context-ready digest: None when there is no paper OR nothing distilled.

    An all-None digest (distillation still pending) carries no information for
    the agents — handing them six nulls instead of one null field would only
    dress absence up as data.
    """
    if paper is None:
        return None
    if all(v is None for v in paper.digest.values()):
        return None
    return dict(paper.digest)
