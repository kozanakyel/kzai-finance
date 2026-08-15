"""Shared input context bundle passed to all simulation agents."""
from __future__ import annotations

from datetime import date
from typing import Optional

from pydantic import BaseModel

from ai.schemas.simulation.scenario import OracleScenarioSet


class ContextMarketStats(BaseModel):
    """Regime statistics for the lookback window, from ``core.analytics``.

    Distinct from ``SimulationContext.volatility``, which is a single bar's
    intraday range ``(high - low) / open * 100``. ``realized_vol_pct`` here is
    the close-to-close daily sigma over the whole window — a different number
    with a similar name, so prompts must say which one they mean.

    Metrics are nullable by the WS1 rule: a window too short for a moment
    yields ``None`` rather than an invented value.
    """

    realized_vol_pct: Optional[float] = None   # daily sigma of log returns, in percent
    excess_kurtosis: Optional[float] = None    # 0 = normal, >0 = fat tails
    n_observations: int = 0                    # log returns behind these numbers
    vol_regime: str = "unknown"                # "low" | "normal" | "high" | "unknown"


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
    volatility: float                   # latest bar's intraday range %, not window sigma
    rsi: Optional[float] = None         # Wilder RSI(14); None below 15 closes
    market_stats: Optional[ContextMarketStats] = None
    # Sentiment fields: -1.0 to +1.0. None = no sentiment row for the day —
    # the absence of a measurement, never a synonym for a neutral 0.0.
    overall_sentiment: Optional[float] = None
    politics_sentiment: Optional[float] = None
    fed_sentiment: Optional[float] = None
    trader_sentiment: Optional[float] = None
    bitcoin_sentiment: Optional[float] = None
    news_headlines: list[str] = []      # top 3-5 news headlines
    # Plan 014: the day's distilled multi-source newspaper, {theme: text | None}.
    # None = no paper was available (missing data, NOT a quiet news day).
    # Personality agents receive only their configured sections of it (the agent
    # swaps this field for a per-archetype `newspaper_sections` slice before
    # prompting); scenario/MM/GT agents read the full digest.
    newspaper_digest: Optional[dict[str, Optional[str]]] = None
    # The XGBoost model was removed 2026-08-15; these stay for schema
    # stability and read null — prompts treat null as missing information.
    ml_prediction: str | None = None    # "UP" | "DOWN" | "NEUTRAL" | null
    ml_confidence: float | None = None
    scenarios: Optional[OracleScenarioSet] = None  # filled after ScenarioGeneratorAgent
    warnings: list[str] = []            # degraded-context disclosures (missing price/sentiment)
