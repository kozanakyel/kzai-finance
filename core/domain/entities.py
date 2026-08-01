"""Domain entities for the market pipeline."""
from __future__ import annotations

from datetime import date, datetime
from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field


class PriceDirection(str, Enum):
    UP = "UP"
    DOWN = "DOWN"
    NEUTRAL = "NEUTRAL"


class DailyPrice(BaseModel):
    date: date
    open: float
    high: float
    low: float
    close: float
    volume: float
    buy_volume: float
    sell_volume: float
    price_change_pct: float
    volatility: float
    buy_sell_ratio: float


class NewsItem(BaseModel):
    date: date
    content: str


class DailySentiment(BaseModel):
    date: date
    politics_sentiment: float = 0.0
    fed_sentiment: float = 0.0
    trader_sentiment: float = 0.0
    bitcoin_sentiment: float = 0.0
    overall_sentiment: float = 0.0
    raw_news: str = ""
    explanation: str = ""


class DailyFeatures(BaseModel):
    date: date
    close: float
    volume: float
    price_change_pct: float
    volatility: float
    buy_sell_ratio: float
    politics_sentiment: float
    fed_sentiment: float
    trader_sentiment: float
    bitcoin_sentiment: float
    overall_sentiment: float
    next_day_direction: Optional[PriceDirection] = None


class PredictionResult(BaseModel):
    prediction_date: date
    predicted_direction: PriceDirection
    confidence: float
    feature_importance: dict[str, float]
    explanation: str


class DailyNewspaper(BaseModel):
    """One day's multi-source newspaper for a symbol (plan 014).

    Input data like ``NewsItem``/``DailySentiment`` — one per ``(symbol, date)``,
    upserted, NOT an append-only log. ``digest`` is what the simulation reads:
    one condensed entry per theme, ``None`` for a theme whose source failed or
    yielded nothing usable (never an invented placeholder). ``payload`` keeps the
    full raw ``NewspaperResult`` so any verdict driven by a headline stays
    auditable, and so a failed distillation can be retried from storage without
    paying for the searches again.
    """

    date: date
    generated_at: datetime
    digest: dict[str, Optional[str]] = Field(default_factory=dict)
    queries: dict = Field(default_factory=dict)
    payload: dict = Field(default_factory=dict)
    warnings: list[str] = Field(default_factory=list)
    sources_ok: int = 0
    sources_total: int = 0

