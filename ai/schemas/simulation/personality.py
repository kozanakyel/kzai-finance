"""Pydantic schemas for financial personality types and their decisions."""
from __future__ import annotations

from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field, field_validator


class FinancialPersonalityType(str, Enum):
    FOMO_TRADER = "fomo_trader"
    METHODICAL_INVESTOR = "methodical_investor"
    WHALE_ACCUMULATOR = "whale_accumulator"
    CAUTIOUS_INVESTOR = "cautious_investor"
    SPECULATOR = "speculator"
    PANIC_SELLER = "panic_seller"


class MarketAction(str, Enum):
    BUY = "BUY"
    SELL = "SELL"
    HOLD = "HOLD"


class TimeHorizon(str, Enum):
    SHORT_TERM = "short_term"
    MEDIUM_TERM = "medium_term"
    LONG_TERM = "long_term"


class RiskLevel(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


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


class PersonalityDecision(BaseModel):
    """LLM output from a single FinancialPersonalityAgent evaluation."""

    personality_type: FinancialPersonalityType
    action: MarketAction
    confidence: float = Field(ge=0.0, le=1.0)
    capital_flow_score: float = Field(ge=-1.0, le=1.0)  # negative = outflow, positive = inflow
    time_horizon: TimeHorizon = TimeHorizon.SHORT_TERM
    risk_level: RiskLevel = RiskLevel.MEDIUM
    reasoning: str = ""
    market_impact: float = 0.0  # computed in the agent: capital_share × confidence

    # True when the LLM call failed and this is the agent's neutral HOLD fallback,
    # not a decision the cohort actually made. Without it a persisted run cannot
    # distinguish "this cohort chose to hold" from "this cohort never answered" —
    # and a track record that cannot tell those apart is misleading about its own
    # inputs. Set only by FinancialPersonalityAgent's error path.
    is_fallback: bool = False

    @field_validator("market_impact", mode="before")
    @classmethod
    def _clamp_impact(cls, v: float) -> float:
        return max(0.0, float(v))
