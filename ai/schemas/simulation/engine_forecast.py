"""Schema for one daily numeric-engine forecast (plan 010).

The full record of a $0 engine-forecast run: which θ ran (and where it came
from), which signals tilted it, which seeds were used, and the two horizon
verdicts. Persisted whole into ``simulation_runs.payload`` so any forecast is
reproducible from its own row — same θ + same seeds + same steps ⇒ same verdict.
"""
from __future__ import annotations

from datetime import date, datetime

from pydantic import BaseModel, Field

from ai.engine.forecast import EngineForecast
from ai.schemas.simulation.engine_mapping import EngineParameterSignals


class EngineForecastResult(BaseModel):
    """Everything one engine-forecast run produced and consumed."""

    symbol: str
    forecast_date: date
    generated_at: datetime
    engine_version: str

    short: EngineForecast   # h = 1 step (~1 day)
    medium: EngineForecast  # h = 7 steps (~1 week)

    # θ provenance — which chromosome ran and where it came from.
    theta: dict = Field(default_factory=dict)  # EngineParams.model_dump()
    theta_source: str = "default-theta"  # or "calibration_run:<uuid>"
    calibration_run_id: str | None = None

    # Mapper tilt (None on --no-llm runs).
    signals: EngineParameterSignals | None = None
    mapper_fallback: bool | None = None
    llm_calls: int = 0

    # Run setup.
    latest_price: float = 0.0
    closes_used: int = 0
    source: str = ""
    steps: int = 0
    replications: int = 0
    seed_base: int = 0

    # The day's real XGBoost call, echoed so the row is scoreable on its own.
    # NULL when no prediction was available to echo — the engine does not make an
    # ML prediction, and a fabricated "NEUTRAL" here is scored by the track record
    # as if XGBoost had really said NEUTRAL. `ml_source` records where the value
    # came from so a row is self-describing.
    ml_prediction: str | None = None
    ml_confidence: float | None = None
    ml_source: str | None = None  # e.g. "simulation_run:<uuid>" | None
