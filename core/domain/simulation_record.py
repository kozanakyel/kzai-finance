"""Persistence record for one simulation run — the track record's unit of truth.

An **append-only run log**. Every execution of the simulation chain produces a new
``run_id``; re-running a day never overwrites what was written before. LLM output is
stochastic, so a `(symbol, date)` key would let a second run quietly rewrite history —
and a track record that can be rewritten is not a track record. The evaluator decides
which run of a day counts; the database keeps them all.

The extracted scalar columns are what the evaluator and the app filter and aggregate on.
``payload`` holds the full serialized ``SimulationResult`` so nothing is lost: personality
decisions, scenarios, market-maker and game-theory panels can all be rendered later
without a schema migration. ``core`` may not import ``ai``, so the payload is typed as a
plain dict — only the caller knows where it came from.
"""
from __future__ import annotations

from datetime import date, datetime
from uuid import UUID, uuid4

from pydantic import BaseModel, Field


class SimulationRunRecord(BaseModel):
    """One simulation run, flattened for storage."""

    run_id: UUID = Field(default_factory=uuid4)
    symbol: str
    simulation_date: date
    generated_at: datetime
    # Bumped whenever prompts or aggregation math change: runs from different
    # engine versions are not comparable and must be segmented by the evaluator.
    engine_version: str

    # ── Final verdict ────────────────────────────────────────────────────────
    final_short_term_bias: str
    final_medium_term_bias: str
    final_confidence: float

    # ── Population pressure ──────────────────────────────────────────────────
    total_buy_pressure: float
    total_sell_pressure: float
    total_hold_percentage: float
    weighted_capital_flow: float
    dominant_emotion: str
    net_market_bias: str

    # ── Herding (nullable: unmeasured stays null, never 0.0) ─────────────────
    herding_intensity: float | None = None
    herding_direction: float | None = None
    capital_weighted_herding: float | None = None

    # ── Echoed inputs, so the row is scoreable on its own ────────────────────
    # Nullable for the same reason the herding fields are: a run that had no
    # XGBoost prediction to echo stores NULL, never a fabricated "NEUTRAL". The
    # evaluator scores the XGBoost baseline only over rows that actually carry
    # one, and reports that denominator separately.
    ml_prediction: str | None = None
    ml_confidence: float | None = None
    latest_price: float = 0.0

    # Full SimulationResult.model_dump(mode="json").
    payload: dict = Field(default_factory=dict)
