"""Integration tests for NewspaperRepository against real Supabase (plan 014).

No mocks (project rule). Each test uses a throwaway `T…USDT` symbol and cleans up
in `finally`. The behavior that distinguishes this table from the run logs is
`test_reupsert_overwrites_the_day`: `daily_newspapers` is a per-day INPUT table,
so a second upsert for the same day REPLACES the row instead of appending.
"""
from __future__ import annotations

from datetime import date, datetime
from uuid import uuid4

import pytest
from sqlalchemy import delete

from core.domain.entities import DailyNewspaper
from core.exceptions.errors import NotFoundError
from infra.db.models import DailyNewspaperORM
from infra.db.uow import SqlAlchemyUnitOfWork


def _symbol() -> str:
    return f"T{uuid4().hex[:10].upper()}USDT"


def _paper(day: date, **overrides) -> DailyNewspaper:
    base = dict(
        date=day,
        generated_at=datetime(2026, 8, 1, 18, 5, 0),
        digest={
            "macro_economic": "Fed held rates; DXY softened.",
            "regulatory_political": None,
            "market_analysis": "ETF inflows resumed after a 3-day pause.",
            "geopolitical_global": None,
            "technical_trading": "BTC defended the 90k shelf twice.",
            "social_pulse": "Crowd euphoric about the ETF headline.",
        },
        queries={"macro_economic": "fed rates bitcoin"},
        payload={"asset": "BTC", "source_results": [{"source_name": "tavily"}]},
        warnings=["xai_x failed: [ERROR] timeout"],
        sources_ok=5,
        sources_total=6,
    )
    base.update(overrides)
    return DailyNewspaper(**base)


async def _cleanup(symbol: str) -> None:
    async with SqlAlchemyUnitOfWork() as uow:
        assert uow.session is not None
        await uow.session.execute(
            delete(DailyNewspaperORM).where(DailyNewspaperORM.symbol == symbol)
        )


@pytest.mark.asyncio
async def test_round_trip_preserves_every_field() -> None:
    symbol = _symbol()
    day = date(2026, 8, 1)
    paper = _paper(day)
    try:
        async with SqlAlchemyUnitOfWork() as uow:
            assert uow.newspapers is not None
            await uow.newspapers.upsert_many(symbol, [paper])

        async with SqlAlchemyUnitOfWork() as uow:
            assert uow.newspapers is not None
            fetched = await uow.newspapers.fetch_by_date(symbol, day)

        assert fetched is not None
        assert fetched.date == day
        assert fetched.digest == paper.digest
        assert fetched.digest["regulatory_political"] is None  # null survives JSONB
        assert fetched.queries == paper.queries
        assert fetched.payload == paper.payload
        assert fetched.warnings == paper.warnings
        assert fetched.sources_ok == 5
        assert fetched.sources_total == 6
    finally:
        await _cleanup(symbol)


@pytest.mark.asyncio
async def test_reupsert_overwrites_the_day() -> None:
    """Per-day input table: same (symbol, date) replaces, never appends."""
    symbol = _symbol()
    day = date(2026, 8, 1)
    try:
        async with SqlAlchemyUnitOfWork() as uow:
            assert uow.newspapers is not None
            await uow.newspapers.upsert_many(symbol, [_paper(day)])
        async with SqlAlchemyUnitOfWork() as uow:
            assert uow.newspapers is not None
            await uow.newspapers.upsert_many(
                symbol, [_paper(day, sources_ok=6, warnings=[])]
            )

        async with SqlAlchemyUnitOfWork() as uow:
            assert uow.newspapers is not None
            rows = await uow.newspapers.fetch_range(symbol, day, day)

        assert len(rows) == 1
        assert rows[0].sources_ok == 6
        assert rows[0].warnings == []
    finally:
        await _cleanup(symbol)


@pytest.mark.asyncio
async def test_fetch_latest_and_range_ordering() -> None:
    symbol = _symbol()
    d1, d2 = date(2026, 8, 1), date(2026, 8, 2)
    try:
        async with SqlAlchemyUnitOfWork() as uow:
            assert uow.newspapers is not None
            await uow.newspapers.upsert_many(symbol, [_paper(d1), _paper(d2)])

        async with SqlAlchemyUnitOfWork() as uow:
            assert uow.newspapers is not None
            latest = await uow.newspapers.fetch_latest(symbol)
            rows = await uow.newspapers.fetch_range(symbol, d1, d2)

        assert latest is not None and latest.date == d2
        assert [r.date for r in rows] == [d1, d2]
    finally:
        await _cleanup(symbol)


@pytest.mark.asyncio
async def test_delete_missing_raises_not_found() -> None:
    symbol = _symbol()
    with pytest.raises(NotFoundError):
        async with SqlAlchemyUnitOfWork() as uow:
            assert uow.newspapers is not None
            await uow.newspapers.delete_by_date(symbol, date(2026, 8, 1))
