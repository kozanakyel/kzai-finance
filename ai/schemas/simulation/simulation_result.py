"""Final structured output of the full financial simulation run."""
from __future__ import annotations

from datetime import date, datetime

from pydantic import BaseModel, Field

from ai.schemas.simulation.game_theory import GameTheoryEvaluation
from ai.schemas.simulation.market_maker import MarketMakerDecision
from ai.schemas.simulation.population import MarketPressureResult
from ai.schemas.simulation.scenario import OracleScenarioSet


class SimulationResult(BaseModel):
    """Complete output of a FinancialSimulationChain run."""

    symbol: str
    simulation_date: date
    market_pressure: MarketPressureResult
    scenarios: OracleScenarioSet
    game_theory: GameTheoryEvaluation
    market_maker: MarketMakerDecision
    final_short_term_bias: str   # "bullish" | "bearish" | "neutral"
    final_medium_term_bias: str
    final_confidence: float = Field(ge=0.0, le=1.0)
    invalidation_condition: str = ""
    risk_warning: str = ""

    # Echoed from SimulationContext so a persisted run is self-describing: the
    # track-record evaluator scores the simulation against the XGBoost baseline
    # straight from the stored row, without rejoining prices or predictions.
    # Nullable since the XGBoost model was removed 2026-08-15 — null means
    # "no model call", never a placeholder verdict.
    ml_prediction: str | None = None   # "UP" | "DOWN" | "NEUTRAL" | null
    ml_confidence: float | None = None
    latest_price: float = 0.0
    generated_at: datetime = Field(default_factory=datetime.utcnow)
    warnings: list[str] = Field(default_factory=list)
