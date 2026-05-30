"""Pydantic schemas for simulated market maker incentive analysis."""
from __future__ import annotations

from pydantic import BaseModel, Field


class MarketMakerDecision(BaseModel):
    """Simulated market maker behavioral analysis output."""

    short_term_bias: str = "neutral"   # "bullish" | "bearish" | "neutral"
    long_term_bias: str = "neutral"
    preferred_strategy: str = ""       # e.g. "Push price up to trigger FOMO, then distribute"
    liquidity_hunt_zone: str = ""      # e.g. "Stop-losses likely clustered below $X"
    utility_score: float = Field(ge=0.0, le=1.0, default=0.5)  # confidence in this model
    risk_to_strategy: str = ""
    crowded_side: str = "unknown"      # "long" | "short" | "unknown"
    disclaimer: str = (
        "Simulated market maker incentive analysis only. Not financial advice. "
        "This model does not reflect actual market maker intentions or strategies."
    )
