"""Pydantic schema for daily report writer output."""
from __future__ import annotations

from pydantic import BaseModel, Field


class CitationResponse(BaseModel):
    url: str
    title: str
    note: str = ""


class RiskMatrixResponse(BaseModel):
    risk: str
    likelihood: str
    impact: str
    monitoring_signal: str = ""


class ScenarioResponse(BaseModel):
    name: str
    price_target: float | None = None
    probability: str = ""
    narrative: str


class DailyReportResponse(BaseModel):
    executive_summary: str
    market_overview: str
    sentiment_summary: str
    news_and_macro: str
    prediction_outlook: str
    feature_drivers: str
    risk_matrix: list[RiskMatrixResponse] = Field(default_factory=list)
    scenarios: list[ScenarioResponse] = Field(default_factory=list)
    citations: list[CitationResponse] = Field(default_factory=list)
