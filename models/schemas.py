"""
Pydantic models for data validation and serialization.
All data flows through these schemas.
"""
from pydantic import BaseModel
from datetime import date
from typing import Optional
from enum import Enum


class PriceDirection(str, Enum):
    """Price direction classification for ML target."""
    UP = "UP"
    DOWN = "DOWN"
    NEUTRAL = "NEUTRAL"


class DailyPrice(BaseModel):
    """Daily aggregated price data from Binance."""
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


class DailySentiment(BaseModel):
    """Daily sentiment scores from news analysis."""
    date: date
    politics_sentiment: float = 0.0
    fed_sentiment: float = 0.0
    trader_sentiment: float = 0.0
    bitcoin_sentiment: float = 0.0
    overall_sentiment: float = 0.0
    raw_news: str = ""
    explanation: str = ""


class DailyFeatures(BaseModel):
    """Combined daily features for ML model."""
    date: date
    # Price features
    close: float
    volume: float
    price_change_pct: float
    volatility: float
    buy_sell_ratio: float
    # Sentiment features
    politics_sentiment: float
    fed_sentiment: float
    trader_sentiment: float
    bitcoin_sentiment: float
    overall_sentiment: float
    # Target variable (None for prediction day)
    next_day_direction: Optional[PriceDirection] = None


class PredictionResult(BaseModel):
    """Model prediction output."""
    prediction_date: date
    predicted_direction: PriceDirection
    confidence: float
    feature_importance: dict
    explanation: str
