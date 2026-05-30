"""Pydantic schemas for population-level market pressure aggregation."""
from __future__ import annotations

from pydantic import BaseModel, Field

from ai.schemas.simulation.personality import PersonalityDecision


class DominantEmotion(str):
    GREED = "greed"
    FEAR = "fear"
    UNCERTAINTY = "uncertainty"
    NEUTRAL = "neutral"


class NetMarketBias(str):
    BULLISH = "bullish"
    BEARISH = "bearish"
    NEUTRAL = "neutral"


class MarketPressureResult(BaseModel):
    """Aggregated output from all personality agents — numeric market pressure."""

    total_buy_pressure: float = Field(ge=0.0, le=1.0)
    total_sell_pressure: float = Field(ge=0.0, le=1.0)
    total_hold_percentage: float = Field(ge=0.0, le=1.0)
    weighted_capital_flow: float = Field(ge=-1.0, le=1.0)  # -1 = max outflow, +1 = max inflow
    dominant_emotion: str  # "greed" | "fear" | "uncertainty" | "neutral"
    net_market_bias: str   # "bullish" | "bearish" | "neutral"
    bias_strength: float = Field(ge=0.0, le=1.0)
    decisions: list[PersonalityDecision] = Field(default_factory=list)
    total_market_impact: float = 0.0   # sum of all individual impacts
