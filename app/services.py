"""Sync, cached data access and row shaping for the Streamlit app — the only DB
touchpoint, and (plan 016 stage 3) the service layer the read-only API reuses.

Every page reads through these functions; none of them calls a model. That is
what makes the "$0 to browse" guarantee checkable in one file: the imports below
reach ``infra.db`` and the pure evaluator, never ``ai.chains`` or ``infra.llm``.

Two layers live here on purpose:

* **Loaders** (``get_*``) hit the database once per cache window and return the
  stored pydantic rows unchanged.
* **Shaping** (everything else) is pure: it takes those rows and returns the
  dicts, series and small view models the pages render. Stage 3 serves the
  same shapes as JSON, so nothing in this layer knows about Streamlit widgets.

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
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Any, Awaitable, Callable, TypeVar
from uuid import UUID

import streamlit as st
from dotenv import load_dotenv

REPO_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(REPO_ROOT / ".env", override=True)

from ai.evaluation.crowd_record import (  # noqa: E402
    CrowdTrackRecord,
    evaluate_crowd,
    latest_run_per_day,
)
from core.config.settings import settings  # noqa: E402
from core.domain.crowd import CrowdRunRecord, Persona, PersonaDayRecord  # noqa: E402
from core.domain.entities import DailyPrice  # noqa: E402
from core.domain.evaluation import MIN_CREDIBLE_SAMPLE  # noqa: E402

T = TypeVar("T")

CACHE_TTL_SECONDS = 300
DEFAULT_POPULATION = "btc-v1"
DEFAULT_SYMBOL = settings.default_symbol

# The analyst note's four reads, in the order `main.py crowd-day` prints them.
NARRATIVE_SECTIONS: tuple[tuple[str, str], ...] = (
    ("Market maker", "market_maker_read"),
    ("Game theory", "game_theory_read"),
    ("The crowd", "crowd_read"),
    ("What changed", "what_changed"),
)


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


def clear_caches() -> None:
    """Drop every cached read (there is no write path in the app any more)."""
    for loader in (
        get_crowd_runs, get_persona_days, get_population_days,
        get_prices, get_personas, get_latest_persona_states,
    ):
        loader.clear()


# ── Shaping: pure functions over stored rows ─────────────────────────────────

def crowd_days(runs: list[CrowdRunRecord]) -> list[date]:
    """Distinct stored days, newest first — the date picker's options."""
    return sorted({r.simulation_date for r in runs}, reverse=True)


def newest_run(runs: list[CrowdRunRecord]) -> CrowdRunRecord | None:
    """The latest run of the newest day, or None when nothing is stored."""
    scored = latest_run_per_day(runs)
    return scored[-1] if scored else None


@dataclass
class CrowdDay:
    """One stored day as the Today page shows it: the newest run plus its people."""

    run: CrowdRunRecord
    persona_days: list[PersonaDayRecord]
    n_runs_stored: int                       # >1 means the day was run more than once
    market: dict = field(default_factory=dict)
    sentiment: dict = field(default_factory=dict)
    narrative: dict = field(default_factory=dict)
    sections_present: list[str] = field(default_factory=list)

    @property
    def has_note(self) -> bool:
        return bool(self.narrative) and not self.narrative.get("is_fallback")


def crowd_day(population_id: str, symbol: str, day: date) -> CrowdDay | None:
    """Mirror of ``main.py crowd-day``: the newest run stored for ``day`` and its rows."""
    runs = [r for r in get_crowd_runs(population_id, symbol) if r.simulation_date == day]
    if not runs:
        return None
    run = max(runs, key=lambda r: r.generated_at)
    payload = run.payload or {}
    return CrowdDay(
        run=run,
        persona_days=get_persona_days(run.run_id),
        n_runs_stored=len(runs),
        market=payload.get("market") or {},
        sentiment=payload.get("sentiment") or {},
        narrative=payload.get("narrative") or {},
        sections_present=list(payload.get("newspaper_sections_present") or []),
    )


def verdict_line(run: CrowdRunRecord) -> str:
    """One sentence for the landing page and the API's ``/crowd/latest`` summary."""
    return (
        f"{run.symbol} {run.simulation_date}: crowd verdict {run.verdict.upper()} "
        f"(net flow {run.flow_ratio * 100:+.2f}% of equity, margin {run.verdict_margin * 100:.0f}%), "
        f"heads {run.heads_buy}/{run.heads_sell}/{run.heads_hold} buy/sell/hold, "
        f"trap side {run.trap_side.replace('_', ' ')}."
    )


def persona_rows(days: list[PersonaDayRecord]) -> list[dict]:
    """The 36-person table, sorted archetype then code, as flat dicts."""
    rows = []
    for d in sorted(days, key=lambda x: (x.archetype, x.persona_code)):
        after = d.state_after
        rows.append(
            {
                "code": d.persona_code,
                "archetype": d.archetype,
                "model": d.model,
                "action": d.order.side.value,
                "trigger": d.decision.trigger,
                "order_usd": round(d.order.usd, 2),
                "requested_pct": d.decision.size_pct,
                "executed_pct": d.order.executed_pct,
                "capped": d.order.capped,
                "confidence": d.decision.confidence,
                "equity_usd": round(after.equity_usd, 2),
                "pnl_pct": None if after.unrealized_pnl_pct is None else round(after.unrealized_pnl_pct, 2),
                "realized_pnl_usd": round(after.realized_pnl_usd, 2),
                "drawdown_pct": round(after.drawdown_pct, 2),
                "mood": after.mood,
                "fallback": d.decision.is_fallback,
                "fallback_reason": d.decision.fallback_reason,
                "journal": d.decision.journal,
                "cost_usd": d.cost_usd,
                "latency_s": d.latency_s,
            }
        )
    return rows


def payoff_rows(run: CrowdRunRecord) -> list[dict]:
    """The computed payoff matrix, one row per price shock."""
    return [
        {
            "shock_pct": f.shock_pct,
            "forced_sell_usd": round(f.forced_sell_usd, 2),
            "n_forced_sellers": f.n_forced_sellers,
            "forced_buy_usd": round(f.forced_buy_usd, 2),
            "n_forced_buyers": f.n_forced_buyers,
        }
        for f in sorted(run.forced_flows, key=lambda f: f.shock_pct)
    ]


def crowd_record(population_id: str, symbol: str) -> CrowdTrackRecord | None:
    """Score the stored record — pure counting over the cached lists, zero cost."""
    runs = get_crowd_runs(population_id, symbol)
    if not runs:
        return None
    return evaluate_crowd(runs, get_population_days(population_id, symbol), get_prices(symbol))


def is_credible(report: CrowdTrackRecord) -> bool:
    """Same floor as the legacy track record: below it the sample is plumbing, not proof."""
    return report.n_days_scored >= MIN_CREDIBLE_SAMPLE


@dataclass
class EquitySeries:
    """Aligned per-day series for the Record charts (latest run per day)."""

    dates: list[date]
    crowd_equity: list[float]
    buy_and_hold_equity: list[float]     # crowd start equity riding the close
    mm_equity: list[float]
    mm_fee_income: list[float]
    closes: list[float | None]


def equity_series(
    runs: list[CrowdRunRecord],
    persona_days: list[PersonaDayRecord],
    prices: list[DailyPrice],
) -> EquitySeries:
    """Crowd equity, a buy-and-hold twin, and the market-maker book, day by day.

    Buy-and-hold starts from the crowd's *starting* equity (the sum of every
    persona's ``state_before`` on the first scored day) and follows the stored
    close, so the two lines share one axis and one starting point. Days without
    a stored close fall back to the run's own close.
    """
    scored = latest_run_per_day(runs)
    if not scored:
        return EquitySeries([], [], [], [], [], [])
    first = scored[0]
    kept = first.run_id
    start_equity = sum(d.state_before.equity_usd for d in persona_days if d.run_id == kept)
    close_by_date = {p.date: p.close for p in prices}
    first_close = close_by_date.get(first.simulation_date, first.close)

    dates, crowd, bah, mm, fees, closes = [], [], [], [], [], []
    for r in scored:
        close = close_by_date.get(r.simulation_date, r.close)
        dates.append(r.simulation_date)
        crowd.append(r.crowd_equity_usd)
        bah.append(start_equity * close / first_close if first_close else start_equity)
        mm.append(r.market_maker.equity_usd)
        fees.append(r.market_maker.fee_income_usd)
        closes.append(close)
    return EquitySeries(dates, crowd, bah, mm, fees, closes)


def people_rows(personas: list[Persona], latest: dict[str, PersonaDayRecord]) -> list[dict]:
    """The roster joined to each person's newest wallet, mood and journal line."""
    rows = []
    for p in sorted(personas, key=lambda x: (x.archetype, x.persona_code)):
        state = latest.get(p.persona_code)
        after = state.state_after if state else None
        rows.append(
            {
                "code": p.persona_code,
                "archetype": p.archetype,
                "model": p.model,
                "reasoning_effort": p.reasoning_effort,
                "backstory": p.traits.get("backstory", ""),
                "loss_tolerance_pct": p.traits.get("loss_tolerance_pct"),
                "patience_days": p.traits.get("patience_days"),
                "leverage": p.traits.get("leverage"),
                "reads": dict(p.reads),
                "sees_whale_alert": p.sees_whale_alert,
                "sees_retail_chatter": p.sees_retail_chatter,
                "initial_cash_usd": p.initial_cash_usd,
                "initial_btc_fraction": p.initial_btc_fraction,
                "as_of": state.simulation_date if state else None,
                "cash_usd": None if after is None else round(after.cash_usd, 2),
                "btc_units": None if after is None else round(after.btc_units, 6),
                "equity_usd": None if after is None else round(after.equity_usd, 2),
                "pnl_pct": None if after is None or after.unrealized_pnl_pct is None
                else round(after.unrealized_pnl_pct, 2),
                "realized_pnl_usd": None if after is None else round(after.realized_pnl_usd, 2),
                "mood": None if after is None else after.mood,
                "last_actions": [] if after is None else list(after.last_actions),
                "last_journal": (after.journal[-1] if after and after.journal else ""),
                "days_in_position": None if after is None else after.days_in_position,
            }
        )
    return rows


def reads_summary(reads: dict[str, str]) -> str:
    """'macro (full), social (headlines)' — the reading map as one line."""
    if not reads:
        return "nothing"
    return ", ".join(f"{section} ({depth})" for section, depth in sorted(reads.items()))

