"""Integration tests for CalibrationRepository against real Supabase.

No mocks (project rule). Each test uses a throwaway `T…USDT` symbol and cleans up in
`finally`, so nothing accumulates in the shared database.

The two tests that matter most: `test_two_runs_same_day_both_survive` (the append-only
guarantee — a rewritable verdict history proves nothing) and
`test_best_params_revalidate_as_engine_params` (the stored θ must round-trip through
the pinned 29-gene chromosome contract).
"""
from __future__ import annotations

from datetime import date, datetime
from uuid import uuid4

import pytest
from sqlalchemy import delete

from ai.engine import EngineParams
from core.domain.calibration_record import CalibrationRunRecord
from core.exceptions.errors import NotFoundError
from infra.db.models import CalibrationORM
from infra.db.uow import SqlAlchemyUnitOfWork


def _symbol() -> str:
    return f"T{uuid4().hex[:10].upper()}USDT"


def _record(symbol: str, day: date, **overrides) -> CalibrationRunRecord:
    base = dict(
        symbol=symbol,
        calibration_date=day,
        generated_at=datetime(2026, 7, 25, 12, 0, 0),
        calibrator_version="test-calibrator",
        source="db",
        window=550,
        holdout=150,
        closes_loaded=638,
        elapsed_seconds=12.5,
        ga_seed=42,
        engine_seed=10_000,
        best_fitness=0.81,
        default_fitness=2.54,
        calibrated_oos_fitness=2.54,
        default_oos_fitness=6.15,
        verdict="MET",
        run_dir=f"{symbol}_20260725_120000",
        best_params=EngineParams().model_dump(),
        payload={"symbol": symbol, "note": "test payload"},
    )
    base.update(overrides)
    return CalibrationRunRecord(**base)


async def _cleanup(symbol: str) -> None:
    async with SqlAlchemyUnitOfWork() as uow:
        assert uow.session is not None
        await uow.session.execute(
            delete(CalibrationORM).where(CalibrationORM.symbol == symbol)
        )


# ── Round-trip ───────────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_round_trip_preserves_every_field() -> None:
    symbol = _symbol()
    day = date(2026, 7, 25)
    record = _record(symbol, day)
    try:
        async with SqlAlchemyUnitOfWork() as uow:
            assert uow.calibrations is not None
            await uow.calibrations.upsert_many([record])

        async with SqlAlchemyUnitOfWork() as uow:
            assert uow.calibrations is not None
            fetched = await uow.calibrations.fetch_by_date(symbol, day)

        assert len(fetched) == 1
        assert fetched[0] == record
    finally:
        await _cleanup(symbol)


@pytest.mark.asyncio
async def test_best_params_revalidate_as_engine_params() -> None:
    """The stored θ must survive as a valid chromosome — the daily flow depends on it."""
    symbol = _symbol()
    day = date(2026, 7, 25)
    theta = EngineParams(a_up=0.15, noise_sigma=0.007, herding_threshold=0.22)
    record = _record(symbol, day, best_params=theta.model_dump())
    try:
        async with SqlAlchemyUnitOfWork() as uow:
            assert uow.calibrations is not None
            await uow.calibrations.upsert_many([record])

        async with SqlAlchemyUnitOfWork() as uow:
            assert uow.calibrations is not None
            fetched = await uow.calibrations.fetch_latest(symbol)

        assert fetched is not None
        revalidated = EngineParams.model_validate(fetched.best_params)
        assert revalidated == theta
    finally:
        await _cleanup(symbol)


# ── Append-only guarantees ───────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_two_runs_same_day_both_survive() -> None:
    symbol = _symbol()
    day = date(2026, 7, 25)
    first = _record(symbol, day, verdict="NOT MET")
    second = _record(
        symbol, day,
        generated_at=datetime(2026, 7, 25, 18, 0, 0),
        verdict="MET",
    )
    try:
        async with SqlAlchemyUnitOfWork() as uow:
            assert uow.calibrations is not None
            await uow.calibrations.upsert_many([first])
        async with SqlAlchemyUnitOfWork() as uow:
            assert uow.calibrations is not None
            await uow.calibrations.upsert_many([second])

        async with SqlAlchemyUnitOfWork() as uow:
            assert uow.calibrations is not None
            fetched = await uow.calibrations.fetch_by_date(symbol, day)
            latest = await uow.calibrations.fetch_latest(symbol)

        assert len(fetched) == 2
        assert [r.verdict for r in fetched] == ["NOT MET", "MET"]  # oldest first
        assert latest is not None and latest.run_id == second.run_id
    finally:
        await _cleanup(symbol)


@pytest.mark.asyncio
async def test_re_upserting_the_same_run_id_is_idempotent() -> None:
    symbol = _symbol()
    day = date(2026, 7, 25)
    record = _record(symbol, day)
    try:
        async with SqlAlchemyUnitOfWork() as uow:
            assert uow.calibrations is not None
            await uow.calibrations.upsert_many([record])
        async with SqlAlchemyUnitOfWork() as uow:
            assert uow.calibrations is not None
            await uow.calibrations.upsert_many([record])

        async with SqlAlchemyUnitOfWork() as uow:
            assert uow.calibrations is not None
            fetched = await uow.calibrations.fetch_by_date(symbol, day)

        assert len(fetched) == 1
    finally:
        await _cleanup(symbol)


# ── fetch_latest_met ─────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_fetch_latest_met_skips_not_met_runs() -> None:
    symbol = _symbol()
    met_day = date(2026, 7, 24)
    not_met_day = date(2026, 7, 25)
    met = _record(symbol, met_day, verdict="MET")
    newer_not_met = _record(
        symbol, not_met_day,
        generated_at=datetime(2026, 7, 25, 18, 0, 0),
        verdict="NOT MET",
    )
    try:
        async with SqlAlchemyUnitOfWork() as uow:
            assert uow.calibrations is not None
            await uow.calibrations.upsert_many([met, newer_not_met])

        async with SqlAlchemyUnitOfWork() as uow:
            assert uow.calibrations is not None
            latest_met = await uow.calibrations.fetch_latest_met(symbol)

        assert latest_met is not None
        assert latest_met.run_id == met.run_id
    finally:
        await _cleanup(symbol)


@pytest.mark.asyncio
async def test_fetch_latest_met_ignores_fake_source_runs() -> None:
    """A MET verdict earned on synthetic closes must never steer production.

    Regression test for the 2026-07-25 → 08-01 incident: a `fake:default` smoke
    run was the only MET row, so every daily engine forecast adopted a θ that
    had never seen a real market.
    """
    symbol = _symbol()
    day = date(2026, 7, 25)
    fake_met = _record(
        symbol, day, source="fake:default",
        generated_at=datetime(2026, 7, 25, 14, 0, 0),   # newer than the real one
    )
    real_not_met = _record(symbol, day, source="binance", verdict="NOT MET")
    try:
        async with SqlAlchemyUnitOfWork() as uow:
            assert uow.calibrations is not None
            await uow.calibrations.upsert_many([fake_met, real_not_met])

        async with SqlAlchemyUnitOfWork() as uow:
            assert uow.calibrations is not None
            latest_met = await uow.calibrations.fetch_latest_met(symbol)

        # The fake MET is excluded and the real run is NOT MET -> default θ.
        assert latest_met is None
    finally:
        await _cleanup(symbol)


@pytest.mark.asyncio
async def test_fetch_latest_met_returns_none_when_nothing_met() -> None:
    symbol = _symbol()
    day = date(2026, 7, 25)
    record = _record(symbol, day, verdict="NOT MET")
    try:
        async with SqlAlchemyUnitOfWork() as uow:
            assert uow.calibrations is not None
            await uow.calibrations.upsert_many([record])

        async with SqlAlchemyUnitOfWork() as uow:
            assert uow.calibrations is not None
            latest_met = await uow.calibrations.fetch_latest_met(symbol)

        assert latest_met is None
    finally:
        await _cleanup(symbol)


# ── Misc ─────────────────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_unknown_symbol_returns_empty() -> None:
    async with SqlAlchemyUnitOfWork() as uow:
        assert uow.calibrations is not None
        assert await uow.calibrations.fetch_all(_symbol()) == []
        assert await uow.calibrations.fetch_latest(_symbol()) is None
        assert await uow.calibrations.fetch_latest_met(_symbol()) is None


@pytest.mark.asyncio
async def test_delete_by_date_raises_when_absent() -> None:
    async with SqlAlchemyUnitOfWork() as uow:
        assert uow.calibrations is not None
        with pytest.raises(NotFoundError):
            await uow.calibrations.delete_by_date(_symbol(), date(2026, 7, 25))


@pytest.mark.asyncio
async def test_datastore_facade_round_trip(real_store) -> None:
    symbol = _symbol()
    day = date(2026, 7, 25)
    record = _record(symbol, day)
    try:
        await real_store.upsert_calibrations([record])
        fetched = await real_store.fetch_all_calibrations(symbol)
        latest_met = await real_store.fetch_latest_met_calibration(symbol)
        symbols = await real_store.list_calibration_symbols()

        assert fetched == [record]
        assert latest_met is not None and latest_met.run_id == record.run_id
        assert symbol in symbols
    finally:
        await _cleanup(symbol)
