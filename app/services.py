"""Sync, cached data access for the Streamlit app — the only DB touchpoint of the pages.

The shaping and use-case functions live in ``app/queries.py`` (Streamlit-free,
shared with the read-only API); this module only adds the per-call engine and
``st.cache_data`` around them, and re-exports the names the pages import.
None of it calls a model: the "$0 to browse" guarantee is checkable here and in
``app/queries.py`` together.

Why not reuse the global engine in ``infra/db/session.py``
----------------------------------------------------------
That engine holds a connection *pool*, and asyncpg connections are bound to the
event loop they were created on. Streamlit re-executes the script on every
interaction and each ``asyncio.run()`` here spins up a fresh loop — so a pooled
connection checked out on interaction 2 would still be attached to interaction
1's (closed) loop and die with "attached to a different loop". The fix is the
same as ``tests/conftest.py::db_session``: a throwaway NullPool engine per call,
disposed before the loop closes. ``st.cache_data`` (TTL 300s) keeps that from
costing a reconnect per rerun. (The API runs one event loop, so it uses the
pooled engine directly — see ``api/main.py``.)

`load_dotenv` runs at import so `settings.database_url` sees the real `.env`
regardless of how Streamlit was launched.
"""
from __future__ import annotations

import asyncio
from datetime import date
from pathlib import Path
from typing import Any, Awaitable, Callable, TypeVar
from uuid import UUID

import streamlit as st
from dotenv import load_dotenv

REPO_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(REPO_ROOT / ".env", override=True)

from ai.evaluation.crowd_record import CrowdTrackRecord  # noqa: E402
from app.queries import (  # noqa: E402,F401 - re-exported for the pages and tests
    DEFAULT_POPULATION,
    DEFAULT_SYMBOL,
    NARRATIVE_SECTIONS,
    RECENT_MESSAGE_DAYS,
    CrowdDay,
    EquitySeries,
    belief_line,
    beliefs_view,
    crowd_days,
    equity_series,
    evaluate_crowd,
    is_credible,
    make_crowd_day,
    messages_view,
    newest_run,
    payoff_rows,
    persona_rows,
    people_rows,
    pick_day_run,
    reads_summary,
    resolve_population,
    verdict_line,
)
from core.config.settings import settings  # noqa: E402
from core.domain.crowd import CrowdRunRecord, Persona, PersonaBelief, PersonaDayRecord, PersonaMessage  # noqa: E402
from core.domain.entities import DailyPrice  # noqa: E402
from core.domain.evaluation import MIN_CREDIBLE_SAMPLE  # noqa: E402,F401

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


# ── Loaders: one DB round-trip each, cached ──────────────────────────────────

@st.cache_data(ttl=CACHE_TTL_SECONDS, show_spinner="Loading crowd runs…")
def get_crowd_runs(population_id: str, symbol: str) -> list[CrowdRunRecord]:
    """Every stored crowd run, oldest first; a day run twice appears twice."""
    return _run_with_fresh_store(lambda store: store.fetch_all_crowd_runs(population_id, symbol))


@st.cache_data(ttl=CACHE_TTL_SECONDS, show_spinner="Loading the day's people…")
def get_persona_days(run_id: UUID) -> list[PersonaDayRecord]:
    """The persona rows of one run, by persona code."""
    return _run_with_fresh_store(lambda store: store.fetch_persona_days(run_id))


@st.cache_data(ttl=CACHE_TTL_SECONDS, show_spinner="Loading persona history…")
def get_population_days(population_id: str, symbol: str) -> list[PersonaDayRecord]:
    """Every persona row of the population, oldest first (the evaluator's input)."""
    return _run_with_fresh_store(lambda store: store.fetch_population_days(population_id, symbol))


@st.cache_data(ttl=CACHE_TTL_SECONDS, show_spinner="Loading price history…")
def get_prices(symbol: str) -> list[DailyPrice]:
    """Full stored daily price history, oldest first."""
    return _run_with_fresh_store(lambda store: store.fetch_all_prices(symbol))


@st.cache_data(ttl=CACHE_TTL_SECONDS, show_spinner="Loading personas…")
def get_personas(population_id: str) -> list[Persona]:
    """The population roster, by archetype then code."""
    return _run_with_fresh_store(lambda store: store.fetch_personas(population_id))


@st.cache_data(ttl=CACHE_TTL_SECONDS, show_spinner="Loading latest wallets…")
def get_latest_persona_states(population_id: str, symbol: str) -> dict[str, PersonaDayRecord]:
    """Each persona's newest stored row (latest run of the latest day wins)."""
    return _run_with_fresh_store(
        lambda store: store.fetch_latest_persona_states(population_id, symbol, date.max)
    )


@st.cache_data(ttl=CACHE_TTL_SECONDS, show_spinner="Loading what people said…")
def get_messages(population_id: str, symbol: str, start: date, end: date) -> list[PersonaMessage]:
    """Posts, DMs and group messages in a date range (plan 019 stage 5); [] on a database without them."""
    async def work(store):
        try:
            return await store.fetch_persona_messages(population_id, symbol, start, end)
        except Exception:  # noqa: BLE001 - older schema
            return []
    return _run_with_fresh_store(work)


@st.cache_data(ttl=CACHE_TTL_SECONDS, show_spinner="Loading beliefs…")
def get_latest_beliefs(population_id: str, symbol: str) -> dict[str, list[PersonaBelief]]:
    """Each person's current beliefs (plan 019 stage 6); {} on a database without them."""
    async def work(store):
        try:
            return await store.fetch_latest_persona_beliefs(population_id, symbol)
        except Exception:  # noqa: BLE001 - older schema
            return {}
    return _run_with_fresh_store(work)


def clear_caches() -> None:
    """Drop every cached read (there is no write path in the app any more)."""
    for loader in (
        get_crowd_runs, get_persona_days, get_population_days,
        get_prices, get_personas, get_latest_persona_states, active_population,
        get_messages, get_latest_beliefs,
    ):
        loader.clear()


@st.cache_data(ttl=CACHE_TTL_SECONDS, show_spinner=False)
def active_population(symbol: str = DEFAULT_SYMBOL) -> str:
    """The population the pages show (plan 019 stage 2): the default once it has a
    stored day, the newest population with runs before that."""
    return _run_with_fresh_store(lambda store: resolve_population(store, symbol))


# ── Page-level compositions over the cached loaders ──────────────────────────

def crowd_day(population_id: str, symbol: str, day: date) -> CrowdDay | None:
    """Mirror of ``main.py crowd-day`` from the cached run list."""
    run, n_runs = pick_day_run(get_crowd_runs(population_id, symbol), day)
    if run is None:
        return None
    return make_crowd_day(run, get_persona_days(run.run_id), n_runs, None, get_messages(population_id, symbol, day, day))


def crowd_record(population_id: str, symbol: str) -> CrowdTrackRecord | None:
    """Score the stored record — pure counting over the cached lists, zero cost."""
    runs = get_crowd_runs(population_id, symbol)
    if not runs:
        return None
    return evaluate_crowd(runs, get_population_days(population_id, symbol), get_prices(symbol),
                          personas=get_personas(population_id))
