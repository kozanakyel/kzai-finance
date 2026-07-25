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

    # Echoed ML view when a context was built for the mapper; the defaults mean
    # "not this run's input", not a measurement.
    ml_prediction: str = "NEUTRAL"
    ml_confidence: float = 0.5
