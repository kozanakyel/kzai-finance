"""The six behavioural archetypes and their static shares."""
from __future__ import annotations

from enum import Enum

from pydantic import BaseModel, Field


class FinancialPersonalityType(str, Enum):
    FOMO_TRADER = "fomo_trader"
    METHODICAL_INVESTOR = "methodical_investor"
    WHALE_ACCUMULATOR = "whale_accumulator"
    CAUTIOUS_INVESTOR = "cautious_investor"
    SPECULATOR = "speculator"
    PANIC_SELLER = "panic_seller"


class FinancialPersonalityProfile(BaseModel):
    """Static configuration for a single financial personality type.

    population_share and capital_share should both sum to 1.0 across all profiles.
    """

    type: FinancialPersonalityType
    population_share: float = Field(ge=0.0, le=1.0)   # % of total market participants
    capital_share: float = Field(ge=0.0, le=1.0)       # % of total market capital
    risk_tolerance: float = Field(ge=0.0, le=1.0)      # 0 = very risk-averse, 1 = very risky
    news_sensitivity: float = Field(ge=0.0, le=1.0)    # weight on news in decision
    technical_sensitivity: float = Field(ge=0.0, le=1.0)
    sentiment_sensitivity: float = Field(ge=0.0, le=1.0)
    description: str = ""
