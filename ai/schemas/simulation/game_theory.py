"""Pydantic schemas for game-theoretic market structure evaluation."""
from __future__ import annotations

from enum import Enum

from pydantic import BaseModel, Field


class TrapType(str, Enum):
    BULL_TRAP = "bull_trap"
    BEAR_TRAP = "bear_trap"
    NONE = "none"


class GameTheoryEvaluation(BaseModel):
    """Strategic market structure evaluation from the Game Theorist Agent."""

    trap_type: TrapType = TrapType.NONE
    trap_probability: float = Field(ge=0.0, le=1.0, default=0.0)
    dominant_group: str = ""          # which group has most strategic advantage
    payoff_summary: str = ""          # who benefits from each price direction
    strategic_interpretation: str = ""
    short_term_bias: str = "neutral"  # "bullish" | "bearish" | "neutral"
    medium_term_risk: str = "medium"  # "low" | "medium" | "high"
    disclaimer: str = (
        "Simulated game theory analysis only. Not financial advice. "
        "This model does not represent actual market maker intentions."
    )
