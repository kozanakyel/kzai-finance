"""Unit tests for the daily newspaper chain — mocked agent/service/store.

The chain's contract is containment: every test here asserts a rung of the
degradation ladder (``app/market/newspaper/daily_newspaper_chain.py`` docstring), and none of them may
see an exception escape `get_or_create_daily_newspaper`.
"""
from __future__ import annotations

from datetime import date, datetime
from unittest.mock import AsyncMock, MagicMock

import pytest

from app.market.market_day import digest_or_none
from app.market.models import DailyNewspaper
from app.market.newspaper.daily_newspaper_chain import (
    DISTILLATION_FAILED_WARNING,
    get_or_create_daily_newspaper,
)
from app.market.newspaper.newspaper_digest import NEWSPAPER_THEMES, NewspaperDigest
from app.market.newspaper.newspaper_response import (
    NewspaperQueries,
    NewspaperResult,
    SourceResult,
)

DAY = date(2026, 8, 1)
SYMBOL = "BTCUSDT"


def _stored_paper(**overrides) -> DailyNewspaper:
    base = dict(
        date=DAY,
        generated_at=datetime(2026, 8, 1, 18, 5, 0),
        digest={t: (f"{t} briefing" if t != "geopolitical_global" else None)
                for t in NEWSPAPER_THEMES},
        queries={},
        payload={"asset": "BTC", "source_results": [
            {"source_name": "tavily", "query_category": "macro_economic",
             "content": "Fed held rates."},
        ]},
        warnings=[],
        sources_ok=5,
        sources_total=6,
    )
    base.update(overrides)
    return DailyNewspaper(**base)


def _agent_result(n_ok: int = 6) -> NewspaperResult:
    sources = []
    for i, theme in enumerate(NEWSPAPER_THEMES):
        content = f"Real content for {theme}." if i < n_ok else "[ERROR] provider down"
        sources.append(SourceResult(
            source_name=f"src{i}", query_category=theme, query="q", content=content,
        ))
    return NewspaperResult(
        symbol=SYMBOL, asset="BTC", report_date=DAY,
        queries=NewspaperQueries(macro_economic="q"),
        source_results=sources,
        warnings=[] if n_ok == 6 else ["some source failed"],
    )


def _store(existing: list[DailyNewspaper] | None = None) -> MagicMock:
    store = MagicMock()
    store.fetch_newspapers = AsyncMock(return_value=existing or [])
    store.upsert_newspapers = AsyncMock()
    return store


def _digest_service(digest: NewspaperDigest | None = None) -> MagicMock:
    svc = MagicMock()
    if digest is None:
        svc.execute = AsyncMock(side_effect=RuntimeError("LLM down"))
    else:
        svc.execute = AsyncMock(return_value=digest)
    return svc


def _full_digest() -> NewspaperDigest:
    return NewspaperDigest(**{t: f"{t} distilled" for t in NEWSPAPER_THEMES})


# ── Cache behavior ───────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_cache_hit_never_calls_the_agent() -> None:
    stored = _stored_paper()
    agent = MagicMock()
    agent.run = AsyncMock()
    paper = await get_or_create_daily_newspaper(
        SYMBOL, DAY, _store([stored]), newspaper_agent=agent,
    )
    assert paper is stored
    agent.run.assert_not_awaited()


@pytest.mark.asyncio
async def test_read_only_mode_never_creates() -> None:
    agent = MagicMock()
    agent.run = AsyncMock()
    paper = await get_or_create_daily_newspaper(
        SYMBOL, DAY, _store(), create_if_missing=False, newspaper_agent=agent,
    )
    assert paper is None
    agent.run.assert_not_awaited()


# ── Create paths ─────────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_create_persists_and_distills() -> None:
    store = _store()
    agent = MagicMock()
    agent.run = AsyncMock(return_value=_agent_result())
    paper = await get_or_create_daily_newspaper(
        SYMBOL, DAY, store,
        newspaper_agent=agent, digest_service=_digest_service(_full_digest()),
    )
    assert paper is not None
    assert paper.sources_ok == 6 and paper.sources_total == 6
    assert paper.digest["social_pulse"] == "social_pulse distilled"
    assert DISTILLATION_FAILED_WARNING not in paper.warnings
    store.upsert_newspapers.assert_awaited_once()


@pytest.mark.asyncio
async def test_partial_sources_still_produce_a_paper() -> None:
    agent = MagicMock()
    agent.run = AsyncMock(return_value=_agent_result(n_ok=3))
    paper = await get_or_create_daily_newspaper(
        SYMBOL, DAY, _store(),
        newspaper_agent=agent, digest_service=_digest_service(_full_digest()),
    )
    assert paper is not None
    assert paper.sources_ok == 3 and paper.sources_total == 6


@pytest.mark.asyncio
async def test_agent_failure_returns_none_and_persists_nothing() -> None:
    store = _store()
    agent = MagicMock()
    agent.run = AsyncMock(side_effect=RuntimeError("query gen died"))
    paper = await get_or_create_daily_newspaper(SYMBOL, DAY, store, newspaper_agent=agent)
    assert paper is None
    store.upsert_newspapers.assert_not_awaited()


@pytest.mark.asyncio
async def test_all_sources_failed_returns_none_and_persists_nothing() -> None:
    store = _store()
    agent = MagicMock()
    agent.run = AsyncMock(return_value=_agent_result(n_ok=0))
    paper = await get_or_create_daily_newspaper(SYMBOL, DAY, store, newspaper_agent=agent)
    assert paper is None
    store.upsert_newspapers.assert_not_awaited()


@pytest.mark.asyncio
async def test_distillation_failure_persists_raw_with_marker() -> None:
    store = _store()
    agent = MagicMock()
    agent.run = AsyncMock(return_value=_agent_result())
    paper = await get_or_create_daily_newspaper(
        SYMBOL, DAY, store,
        newspaper_agent=agent, digest_service=_digest_service(None),
    )
    assert paper is not None
    assert DISTILLATION_FAILED_WARNING in paper.warnings
    assert all(v is None for v in paper.digest.values())
    store.upsert_newspapers.assert_awaited_once()  # raw sources ARE stored


@pytest.mark.asyncio
async def test_persist_failure_still_returns_the_paper() -> None:
    """Level 2b: the DB hiccup must not throw away a paper already paid for."""
    store = _store()
    store.upsert_newspapers = AsyncMock(side_effect=RuntimeError("db down"))
    agent = MagicMock()
    agent.run = AsyncMock(return_value=_agent_result())
    paper = await get_or_create_daily_newspaper(
        SYMBOL, DAY, store,
        newspaper_agent=agent, digest_service=_digest_service(_full_digest()),
    )
    assert paper is not None
    assert paper.digest["macro_economic"] == "macro_economic distilled"


# ── The 1b heal path ─────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_stored_raw_only_row_is_redistilled_without_new_searches() -> None:
    raw_only = _stored_paper(
        digest={t: None for t in NEWSPAPER_THEMES},
        warnings=[DISTILLATION_FAILED_WARNING],
    )
    store = _store([raw_only])
    agent = MagicMock()
    agent.run = AsyncMock()
    paper = await get_or_create_daily_newspaper(
        SYMBOL, DAY, store,
        newspaper_agent=agent, digest_service=_digest_service(_full_digest()),
    )
    assert paper is not None
    agent.run.assert_not_awaited()  # no new searches — healed from stored payload
    assert DISTILLATION_FAILED_WARNING not in paper.warnings
    assert paper.digest["macro_economic"] == "macro_economic distilled"
    store.upsert_newspapers.assert_awaited_once()


@pytest.mark.asyncio
async def test_heal_failure_returns_the_raw_row_unchanged() -> None:
    raw_only = _stored_paper(
        digest={t: None for t in NEWSPAPER_THEMES},
        warnings=[DISTILLATION_FAILED_WARNING],
    )
    store = _store([raw_only])
    paper = await get_or_create_daily_newspaper(
        SYMBOL, DAY, store, digest_service=_digest_service(None),
    )
    assert paper is raw_only
    store.upsert_newspapers.assert_not_awaited()


# ── digest_or_none ───────────────────────────────────────────────────────────

def test_digest_or_none_handles_absence_and_raw_only() -> None:
    assert digest_or_none(None) is None
    raw_only = _stored_paper(digest={t: None for t in NEWSPAPER_THEMES})
    # All-None digest carries no information — the context gets one honest null.
    assert digest_or_none(raw_only) is None
    real = _stored_paper()
    assert digest_or_none(real) == real.digest
