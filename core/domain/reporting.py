"""Reporting domain models for daily financial report generation."""
from __future__ import annotations

from datetime import date, datetime
from pathlib import Path
from typing import TYPE_CHECKING, Optional

from pydantic import BaseModel, Field, field_validator

from core.domain.entities import DailyFeatures, DailyPrice, DailySentiment, NewsItem, PredictionResult

if TYPE_CHECKING:
    from ai.schemas.simulation.simulation_result import SimulationResult


class DailyReportRequest(BaseModel):
    symbol: str = "BTCUSDT"
    report_date: date
    lookback_days: int = 30
    formats: list[str] = Field(default_factory=lambda: ["md", "pdf"])
    output_dir: Path | None = None
    max_sources: int | None = None

    @field_validator("symbol")
    @classmethod
    def _normalize_symbol(cls, value: str) -> str:
        return value.strip().upper()

    @field_validator("formats")
    @classmethod
    def _normalize_formats(cls, value: list[str]) -> list[str]:
        normalized: list[str] = []
        allowed = {"md", "pdf"}
        for item in value:
            cleaned = item.strip().lower()
            if cleaned and cleaned not in normalized and cleaned in allowed:
                normalized.append(cleaned)
        return normalized or ["md", "pdf"]


class MarketSnapshot(BaseModel):
    symbol: str
    asset: str
    report_date: date
    lookback_days: int
    prices: list[DailyPrice] = Field(default_factory=list)
    news: list[NewsItem] = Field(default_factory=list)
    sentiments: list[DailySentiment] = Field(default_factory=list)
    features: list[DailyFeatures] = Field(default_factory=list)
    prediction: PredictionResult | None = None
    latest_price: DailyPrice | None = None
    previous_price: DailyPrice | None = None
    latest_sentiment: DailySentiment | None = None
    latest_features: DailyFeatures | None = None
    warnings: list[str] = Field(default_factory=list)

    @property
    def price_change_from_previous_close(self) -> float | None:
        if self.latest_price is None or self.previous_price is None or self.previous_price.close == 0:
            return None
        return ((self.latest_price.close - self.previous_price.close) / self.previous_price.close) * 100


class EvidenceItem(BaseModel):
    url: str
    title: str
    source: str
    snippet: str = ""
    summary: str = ""
    raw_content: str = ""
    published_at: str | None = None
    rank: int = 0


class EvidenceBundle(BaseModel):
    query: str
    summary: str = ""
    items: list[EvidenceItem] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)


class ReportSection(BaseModel):
    key: str
    title: str
    content: str


class RiskMatrixItem(BaseModel):
    risk: str
    likelihood: str
    impact: str
    monitoring_signal: str = ""


class ScenarioItem(BaseModel):
    name: str
    price_target: float | None = None
    probability: str = ""
    narrative: str


class CitationEntry(BaseModel):
    url: str
    title: str
    note: str = ""
    source: str = ""


class ChartArtifact(BaseModel):
    key: str
    title: str
    description: str
    path: Path


class DailyFinancialReport(BaseModel):
    request: DailyReportRequest
    snapshot: MarketSnapshot
    evidence: EvidenceBundle
    sections: dict[str, ReportSection]
    risk_matrix: list[RiskMatrixItem] = Field(default_factory=list)
    scenarios: list[ScenarioItem] = Field(default_factory=list)
    citations: list[CitationEntry] = Field(default_factory=list)
    charts: list[ChartArtifact] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    generated_at: datetime = Field(default_factory=datetime.utcnow)
    markdown_path: Path | None = None
    pdf_path: Path | None = None
    manifest_path: Path | None = None
    simulation_result: Optional["SimulationResult"] = None

    model_config = {"arbitrary_types_allowed": True}
