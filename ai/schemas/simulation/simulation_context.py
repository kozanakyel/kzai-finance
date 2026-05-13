"""Shared input context bundle passed to all simulation agents."""
from __future__ import annotations

from datetime import date
from typing import Optional

from pydantic import BaseModel

from ai.schemas.simulation.scenario import OracleScenarioSet


class SimulationContext(BaseModel):
    """Immutable shared input bundle for all simulation agents.

    Built from MarketSnapshot + PredictionResult before the simulation run.
    scenarios is populated after step 1 (ScenarioGeneratorAgent) and then
    passed to subsequent agents.
    """

    symbol: str
    asset: str                          # e.g. "Bitcoin"
    simulation_date: date
    latest_price: float
    price_change_24h_pct: float
    price_change_7d_pct: float
    volatility: float                   # most recent daily volatility %
    rsi: Optional[float] = None
    overall_sentiment: float            # -1.0 to +1.0
    politics_sentiment: float = 0.0
    fed_sentiment: float = 0.0
    trader_sentiment: float = 0.0
    bitcoin_sentiment: float = 0.0
    news_headlines: list[str] = []      # top 3-5 news headlines
    ml_prediction: str = "NEUTRAL"      # "UP" | "DOWN" | "NEUTRAL"
    ml_confidence: float = 0.5
    scenarios: Optional[OracleScenarioSet] = None  # filled after ScenarioGeneratorAgent
