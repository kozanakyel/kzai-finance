"""Integration tests for SimulationRepository against real Supabase.

No mocks (project rule). Each test uses a throwaway `T…USDT` symbol and cleans up in
`finally`, so nothing accumulates in the shared database.

The test that matters most is `test_two_runs_same_day_both_survive`: the append-only
guarantee is the entire basis of the track record's credibility, and it is the one
behaviour a future "let's key it by (symbol, date) like the other tables" refactor
would silently destroy.
"""
from __future__ import annotations

from datetime import date, datetime, timedelta
from uuid import uuid4

import pytest
from sqlalchemy import delete

from core.domain.simulation_record import SimulationRunRecord
from core.exceptions.errors import NotFoundError
from infra.db.models import SimulationORM
from infra.db.uow import SqlAlchemyUnitOfWork


def _symbol() -> str:
    return f"T{uuid4().hex[:10].upper()}USDT"


def _record(symbol: str, day: date, **overrides) -> SimulationRunRecord:
    base = dict(
        symbol=symbol,
        simulation_date=day,
        generated_at=datetime(2026, 7, 5, 12, 0, 0),
        engine_version="test-engine",
        final_short_term_bias="bearish",
        final_medium_term_bias="neutral",
        final_confidence=0.66,
        total_buy_pressure=0.62,
        total_sell_pressure=0.18,
        total_hold_percentage=0.20,
        weighted_capital_flow=0.44,
        dominant_emotion="greed",
        net_market_bias="bullish",
        herding_intensity=0.67,
        herding_direction=0.67,
        capital_weighted_herding=-0.20,
        ml_prediction="UP",
        ml_confidence=0.72,
        latest_price=95_000.0,
        payload={"symbol": symbol, "note": "test payload"},
    )
    base.update(overrides)
    return SimulationRunRecord(**base)


async def _cleanup(symbol: str) -> None:
    async with SqlAlchemyUnitOfWork() as uow:
        assert uow.session is not None
        await uow.session.execute(
            delete(SimulationORM).where(SimulationORM.symbol == symbol)
        )


# ── Round-trip ───────────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_round_trip_preserves_every_field() -> None:
    symbol = _symbol()
    day = date(2026, 7, 5)
    record = _record(symbol, day)
    try:
        async with SqlAlchemyUnitOfWork() as uow:
            assert uow.simulations is not None
            await uow.simulations.upsert_many([record])

        async with SqlAlchemyUnitOfWork() as uow:
            assert uow.simulations is not None
            fetched = await uow.simulations.fetch_by_date(symbol, day)

        assert len(fetched) == 1
        assert fetched[0] == record
    finally:
        await _cleanup(symbol)


@pytest.mark.asyncio
async def test_payload_survives_the_round_trip_intact() -> None:
    """The historical rows keep their full result payload (JSONB) - nested
    structures and non-ASCII text must come back exactly as stored."""
    symbol = _symbol()
    day = date(2026, 7, 5)
    payload = {
        "symbol": symbol,
        "final_short_term_bias": "bullish",
        "scenarios": [{"name": "grind higher", "probability": 0.35, "notes": "\u00fcn\u00efcode kept"}],
        "warnings": [],
        "herding": {"headcount": 0.67, "capital": None},
    }
    record = _record(symbol, day, payload=payload)
    try:
        async with SqlAlchemyUnitOfWork() as uow:
            assert uow.simulations is not None
            await uow.simulations.upsert_many([record])

        async with SqlAlchemyUnitOfWork() as uow:
            assert uow.simulations is not None
            fetched = await uow.simulations.fetch_latest(symbol)

        assert fetched is not None
        assert fetched.payload == payload
    finally:
        await _cleanup(symbol)


@pytest.mark.asyncio
async def test_null_herding_survives_the_round_trip() -> None:
    """Unmeasured stays NULL — it must not come back as 0.0."""
    symbol = _symbol()
    day = date(2026, 7, 5)
    record = _record(
        symbol, day,
        herding_intensity=None,
        herding_direction=None,
        capital_weighted_herding=None,
    )
    try:
        async with SqlAlchemyUnitOfWork() as uow:
            assert uow.simulations is not None
            await uow.simulations.upsert_many([record])

        async with SqlAlchemyUnitOfWork() as uow:
            assert uow.simulations is not None
            fetched = await uow.simulations.fetch_by_date(symbol, day)

        assert fetched[0].herding_intensity is None
        assert fetched[0].herding_direction is None
        assert fetched[0].capital_weighted_herding is None
    finally:
        await _cleanup(symbol)


# ── Append-only guarantee ────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_two_runs_same_day_both_survive() -> None:
    """The append-only guarantee — a re-run must never overwrite the first verdict.

    Same symbol, same simulation_date, different run_id and opposite verdicts. Both
    rows must exist afterwards, ordered oldest-first, with `fetch_latest` returning
    the newer one.
    """
    symbol = _symbol()
    day = date(2026, 7, 5)
    first = _record(
        symbol, day,
        generated_at=datetime(2026, 7, 5, 9, 0, 0),
        final_short_term_bias="bullish",
    )
    second = _record(
        symbol, day,
        generated_at=datetime(2026, 7, 5, 18, 0, 0),
        final_short_term_bias="bearish",
    )
    assert first.run_id != second.run_id
    try:
        async with SqlAlchemyUnitOfWork() as uow:
            assert uow.simulations is not None
            await uow.simulations.upsert_many([first])
        async with SqlAlchemyUnitOfWork() as uow:
            assert uow.simulations is not None
            await uow.simulations.upsert_many([second])

        async with SqlAlchemyUnitOfWork() as uow:
            assert uow.simulations is not None
            same_day = await uow.simulations.fetch_by_date(symbol, day)
            latest = await uow.simulations.fetch_latest(symbol)

        assert len(same_day) == 2
        assert [r.final_short_term_bias for r in same_day] == ["bullish", "bearish"]
        assert latest is not None
        assert latest.run_id == second.run_id
    finally:
        await _cleanup(symbol)


@pytest.mark.asyncio
async def test_re_upserting_the_same_run_id_is_idempotent() -> None:
    """Retrying a write must update in place, not duplicate the run."""
    symbol = _symbol()
    day = date(2026, 7, 5)
    record = _record(symbol, day)
    try:
        async with SqlAlchemyUnitOfWork() as uow:
            assert uow.simulations is not None
            await uow.simulations.upsert_many([record])

        updated = record.model_copy(update={"final_confidence": 0.99})
        async with SqlAlchemyUnitOfWork() as uow:
            assert uow.simulations is not None
            await uow.simulations.upsert_many([updated])

        async with SqlAlchemyUnitOfWork() as uow:
            assert uow.simulations is not None
            rows = await uow.simulations.fetch_by_date(symbol, day)

        assert len(rows) == 1
        assert rows[0].final_confidence == pytest.approx(0.99)
    finally:
        await _cleanup(symbol)


# ── Queries ──────────────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_fetch_range_filters_by_date_and_orders_ascending() -> None:
    symbol = _symbol()
    start = date(2026, 7, 1)
    days = [start + timedelta(days=i) for i in range(4)]
    records = [
        _record(symbol, d, generated_at=datetime(2026, 7, 1 + i, 12, 0, 0))
        for i, d in enumerate(days)
    ]
    try:
        async with SqlAlchemyUnitOfWork() as uow:
            assert uow.simulations is not None
            await uow.simulations.upsert_many(records)

        async with SqlAlchemyUnitOfWork() as uow:
            assert uow.simulations is not None
            in_range = await uow.simulations.fetch_range(symbol, days[1], days[2])
            everything = await uow.simulations.fetch_all(symbol)

        assert [r.simulation_date for r in in_range] == [days[1], days[2]]
        assert [r.simulation_date for r in everything] == days
    finally:
        await _cleanup(symbol)


@pytest.mark.asyncio
async def test_empty_results_for_an_unknown_symbol() -> None:
    async with SqlAlchemyUnitOfWork() as uow:
        assert uow.simulations is not None
        assert await uow.simulations.fetch_all("NONEXISTENT") == []
        assert await uow.simulations.fetch_by_date("NONEXISTENT", date(2000, 1, 1)) == []
        assert await uow.simulations.fetch_latest("NONEXISTENT") is None


@pytest.mark.asyncio
async def test_list_symbols_reports_a_symbol_exactly_once() -> None:
    """Two runs of one symbol appear once — the Streamlit selector's contract."""
    symbol = _symbol()
    day = date(2026, 7, 5)
    try:
        async with SqlAlchemyUnitOfWork() as uow:
            assert uow.simulations is not None
            await uow.simulations.upsert_many(
                [_record(symbol, day), _record(symbol, day + timedelta(days=1))]
            )

        async with SqlAlchemyUnitOfWork() as uow:
            assert uow.simulations is not None
            symbols = await uow.simulations.list_symbols()
            assert symbols.count(symbol) == 1
    finally:
        await _cleanup(symbol)


@pytest.mark.asyncio
async def test_delete_by_date_raises_not_found_when_absent() -> None:
    async with SqlAlchemyUnitOfWork() as uow:
        assert uow.simulations is not None
        with pytest.raises(NotFoundError):
            await uow.simulations.delete_by_date("NONEXISTENT", date(2000, 1, 1))


@pytest.mark.asyncio
async def test_delete_by_date_removes_every_run_of_that_day() -> None:
    symbol = _symbol()
    day = date(2026, 7, 5)
    try:
        async with SqlAlchemyUnitOfWork() as uow:
            assert uow.simulations is not None
            await uow.simulations.upsert_many([
                _record(symbol, day, generated_at=datetime(2026, 7, 5, 9, 0, 0)),
                _record(symbol, day, generated_at=datetime(2026, 7, 5, 18, 0, 0)),
            ])

        async with SqlAlchemyUnitOfWork() as uow:
            assert uow.simulations is not None
            await uow.simulations.delete_by_date(symbol, day)

        async with SqlAlchemyUnitOfWork() as uow:
            assert uow.simulations is not None
            assert await uow.simulations.fetch_by_date(symbol, day) == []
    finally:
        await _cleanup(symbol)


# ── DataStore facade ─────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_datastore_facade_writes_and_reads_runs(real_store) -> None:
    symbol = _symbol()
    day = date(2026, 7, 5)
    record = _record(symbol, day)
    try:
        await real_store.upsert_simulations([record])
        in_range = await real_store.fetch_simulations(symbol, day, day)
        everything = await real_store.fetch_all_simulations(symbol)

        assert [r.run_id for r in in_range] == [record.run_id]
        assert [r.run_id for r in everything] == [record.run_id]
    finally:
        await _cleanup(symbol)
