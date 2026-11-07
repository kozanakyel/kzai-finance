"""``MarketDay``: what the market layer hands the crowd for one symbol and one closed day.

The crowd imports this contract and never provider or newspaper code. The market and
sentiment blocks are built here (pure) in the exact key order people receive them,
because a person's stored input hash depends on that order.
"""
from __future__ import annotations

from datetime import date, timedelta
from typing import Optional

from pydantic import BaseModel, Field

from app.market.analytics import build_market_stats, latest_rsi
from app.market.assets import Asset
from app.market.models import DailyNewspaper, DailyPrice, DailySentiment

# JSONB reorders object keys, so a rebuild from a stored payload restores this order.
MARKET_KEYS: tuple[str, ...] = (
    "date", "close", "price_change_24h_pct", "price_change_7d_pct", "rsi", "volatility", "vol_regime",
)
SENTIMENT_KEYS: tuple[str, ...] = ("overall", "trader", "asset", "fed", "politics")


class MarketDay(BaseModel):
    """One symbol, one closed day: prices with indicators, the paper, the scores."""

    symbol: str
    date: date
    asset: Asset
    close: float
    prices: list[DailyPrice]                       # the lookback window, through ``date``
    market: dict                                   # ``market_block`` output, MARKET_KEYS order
    digest: Optional[dict[str, Optional[str]]] = None   # None = no usable paper
    sentiment: dict[str, Optional[float]]          # SENTIMENT_KEYS order; all None = no row
    sentiment_available: bool = False
    warnings: list[str] = Field(default_factory=list)


def market_block(day: date, prices: list[DailyPrice], price_decimals: int = 2) -> tuple[dict, float] | None:
    """Market snapshot for ``day`` from stored closes up to and including it; None = no close.

    ``price_decimals`` comes from the asset registry."""
    window = [p for p in prices if p.date <= day]
    if not window or window[-1].date != day:
        return None
    latest = window[-1]
    closes = [p.close for p in window]
    prev7 = next((p for p in reversed(window) if p.date <= day - timedelta(days=7)), None)
    chg7 = (latest.close - prev7.close) / prev7.close * 100 if prev7 and prev7.close else None
    rsi = latest_rsi(closes)
    stats = build_market_stats(closes[-30:])
    return (
        {
            "date": day.isoformat(),
            "close": round(latest.close, price_decimals),
            "price_change_24h_pct": round(latest.price_change_pct, 2),
            "price_change_7d_pct": round(chg7, 2) if chg7 is not None else None,
            "rsi": round(rsi, 1) if rsi is not None else None,
            "volatility": round(latest.volatility, 2),
            "vol_regime": stats.vol_regime if stats else "unknown",
        },
        latest.close,
    )


def sentiment_block(row: DailySentiment | None) -> dict[str, Optional[float]]:
    if row is None:
        return dict.fromkeys(SENTIMENT_KEYS)
    return {
        "overall": row.overall_sentiment,
        "trader": row.trader_sentiment,
        "asset": row.asset_sentiment,
        "fed": row.fed_sentiment,
        "politics": row.politics_sentiment,
    }


def digest_or_none(paper: DailyNewspaper | None) -> dict[str, str | None] | None:
    """The context-ready digest: None when there is no paper OR nothing distilled.

    An all-None digest (distillation still pending) carries no information for people:
    handing them six nulls instead of one null field would dress absence up as data.
    """
    if paper is None:
        return None
    if all(v is None for v in paper.digest.values()):
        return None
    return dict(paper.digest)


def in_order(stored: dict, keys: tuple[str, ...]) -> dict:
    """``stored`` with ``keys`` first in that order, then anything else as stored."""
    return {**{k: stored[k] for k in keys if k in stored}, **{k: v for k, v in stored.items() if k not in keys}}


__all__ = ["MARKET_KEYS", "SENTIMENT_KEYS", "MarketDay", "digest_or_none", "in_order", "market_block", "sentiment_block"]
