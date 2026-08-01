"""Sync, cached data access for the Streamlit app — the only DB touchpoint.

Every page reads through these functions; none of them calls an LLM, which is
what makes the "$0 to browse" guarantee checkable in one file.

Why not reuse the global engine in ``infra/db/session.py``
----------------------------------------------------------
That engine holds a connection *pool*, and asyncpg connections are bound to the
event loop they were created on. Streamlit re-executes the script on every
interaction and each ``asyncio.run()`` here spins up a fresh loop — so a pooled
connection checked out on interaction 2 would still be attached to interaction
1's (closed) loop and die with "attached to a different loop". The fix is the
same as ``tests/conftest.py::db_session``: a throwaway NullPool engine per call,
disposed before the loop closes. ``st.cache_data`` (TTL 300s) keeps that from
costing a reconnect per rerun.

`load_dotenv` runs at import so `settings.database_url` sees the real `.env`
regardless of how Streamlit was launched.
"""
from __future__ import annotations

import asyncio
from pathlib import Path
from typing import Any, Awaitable, Callable, TypeVar

import streamlit as st
from dotenv import load_dotenv

REPO_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(REPO_ROOT / ".env", override=True)

from ai.ml.track_record import evaluate_track_record  # noqa: E402
from core.analytics import (  # noqa: E402
    compute_stylized_facts,
    latest_rsi,
    stylized_facts_distance,
)
from core.analytics.stylized_facts import DistanceResult, StylizedFactsReport  # noqa: E402
from core.config.settings import settings  # noqa: E402
from core.domain.calibration_record import CalibrationRunRecord  # noqa: E402
from core.domain.entities import DailyNewspaper, DailyPrice  # noqa: E402
from core.domain.evaluation import TrackRecordReport  # noqa: E402
from core.domain.simulation_record import SimulationRunRecord  # noqa: E402

T = TypeVar("T")

CACHE_TTL_SECONDS = 300


def _run_with_fresh_store(work: Callable[[Any], Awaitable[T]]) -> T:
    """Run one async DB operation on a throwaway NullPool engine.

    ``work`` receives an initialized ``DataStore`` and returns the result. The
    engine is disposed before ``asyncio.run``'s loop closes, so no connection
    outlives its event loop.
    """
    from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
    from sqlalchemy.pool import NullPool

    from infra.db.store import DataStore
    from infra.db.uow import SqlAlchemyUnitOfWork

    async def runner() -> T:
        engine = create_async_engine(
            settings.database_url,
            poolclass=NullPool,
            connect_args={
                "statement_cache_size": 0,
                "prepared_statement_cache_size": 0,
            },
        )
        try:
            session_factory = async_sessionmaker(
                bind=engine, class_=AsyncSession, expire_on_commit=False
            )
            store = DataStore(
                uow_factory=lambda: SqlAlchemyUnitOfWork(session_factory),
                db_engine=engine,
            )
            await store.initialize()
            return await work(store)
        finally:
            await engine.dispose()

    return asyncio.run(runner())


# ── Cached reads (every page except Run) ─────────────────────────────────────

@st.cache_data(ttl=CACHE_TTL_SECONDS, show_spinner="Loading symbols…")
def get_symbols() -> list[str]:
    """Symbols with at least one stored run; default symbol as fallback."""
    symbols = _run_with_fresh_store(lambda store: store.list_simulation_symbols())
    return symbols or [settings.default_symbol]


@st.cache_data(ttl=CACHE_TTL_SECONDS, show_spinner="Loading simulation runs…")
def get_simulations(symbol: str) -> list[SimulationRunRecord]:
    """Every stored run for the symbol, oldest first (multi-run days included)."""
    return _run_with_fresh_store(lambda store: store.fetch_all_simulations(symbol))


@st.cache_data(ttl=CACHE_TTL_SECONDS, show_spinner="Loading price history…")
def get_prices(symbol: str) -> list[DailyPrice]:
    """Full stored daily price history, oldest first."""
    return _run_with_fresh_store(lambda store: store.fetch_all_prices(symbol))


def get_track_record(
    symbol: str,
    horizon_days: int = 1,
    latest_run_only: bool = True,
    engine_version: str | None = None,
    all_engines: bool = False,
    bias_field: str = "short",
) -> TrackRecordReport | None:
    """Score stored runs against realized prices — pure in-memory, zero cost.

    Not cached itself: it recombines the two cached lists above, and
    ``evaluate_track_record`` is counting and division.
    """
    simulations = get_simulations(symbol)
    if not simulations:
        return None
    return evaluate_track_record(
        simulations=simulations,
        prices=get_prices(symbol),
        horizon_days=horizon_days,
        latest_run_only=latest_run_only,
        engine_version=engine_version,
        all_engines=all_engines,
        bias_field=bias_field,
    )


def get_stylized_facts(
    symbol: str,
    window: int = 90,
) -> tuple[StylizedFactsReport, StylizedFactsReport, DistanceResult, float | None] | None:
    """(recent, full, drift, latest_rsi) over stored closes — mirrors `main.py metrics --source db`."""
    prices = get_prices(symbol)
    closes = [p.close for p in prices]
    if len(closes) < 2:
        return None
    full = compute_stylized_facts(prices=closes, label=f"full_{len(closes)}d")
    recent = compute_stylized_facts(
        prices=closes[-(window + 1):], label=f"recent_{window}d"
    )
    drift = stylized_facts_distance(recent, full)
    return recent, full, drift, latest_rsi(closes)


@st.cache_data(ttl=CACHE_TTL_SECONDS, show_spinner="Loading newspapers…")
def get_newspapers(symbol: str) -> list[DailyNewspaper]:
    """Every stored daily newspaper for the symbol, oldest first (plan 014).

    Reading is $0 — papers are created only by the daily cron / `main.py
    newspaper`, never by browsing this app.
    """
    from datetime import date as _date

    return _run_with_fresh_store(
        lambda store: store.fetch_newspapers(symbol, _date(2020, 1, 1), _date.today())
    )


@st.cache_data(ttl=CACHE_TTL_SECONDS, show_spinner="Loading calibration runs…")
def get_calibration_runs() -> list[CalibrationRunRecord]:
    """Every stored calibration run across all symbols, oldest first per symbol.

    The GA dashboard merges these with the local `outputs/calibration/` file scan
    (plan 010 D8) — DB rows are the deploy-independent record, files add live
    in-progress runs and the convergence log.
    """

    async def work(store: Any) -> list[CalibrationRunRecord]:
        records: list[CalibrationRunRecord] = []
        for symbol in await store.list_calibration_symbols():
            records.extend(await store.fetch_all_calibrations(symbol))
        return records

    return _run_with_fresh_store(work)


@st.cache_data(ttl=CACHE_TTL_SECONDS, show_spinner="Loading calibrated θ…")
def get_latest_met_calibration(symbol: str) -> CalibrationRunRecord | None:
    """Newest MET calibration for the symbol — the θ daily flows adopt."""
    return _run_with_fresh_store(lambda store: store.fetch_latest_met_calibration(symbol))


def clear_caches() -> None:
    """Drop all cached reads — call after the Run page persists a new row."""
    get_symbols.clear()
    get_simulations.clear()
    get_prices.clear()
    get_newspapers.clear()
    get_calibration_runs.clear()
    get_latest_met_calibration.clear()
