"""Pydantic schemas for market scenario generation (Oracle/ScenarioGenerator)."""
from __future__ import annotations

from enum import Enum

from pydantic import BaseModel, Field


class ScenarioType(str, Enum):
    BULL = "bull"
    BASE = "base"
    BEAR = "bear"
    SHOCK = "shock"
    LIQUIDITY_SQUEEZE = "liquidity_squeeze"


class FutureScenario(BaseModel):
    """A single probability-weighted future scenario."""

    scenario_type: ScenarioType
    probability: float = Field(ge=0.0, le=1.0)
    price_target_pct: float          # expected % move from current price; can be negative
    key_catalyst: str
    narrative: str
    invalidation_condition: str


class OracleScenarioSet(BaseModel):
    """Complete set of alternative future scenarios for the current market."""

    scenarios: list[FutureScenario] = Field(default_factory=list)
    dominant_scenario: ScenarioType = ScenarioType.BASE
    overall_confidence: float = Field(ge=0.0, le=1.0, default=0.5)
