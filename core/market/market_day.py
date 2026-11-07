"""``MarketDay``: what the market layer hands the crowd for one symbol and one day.

The crowd layer imports this contract and nothing else from the market side: no
provider, no newspaper code. The market block and the sentiment block are built here
(pure) in the exact key order the people receive them, because stored input hashes
depend on that order.
"""
from __future__ import annotations

from datetime import date, timedelta
from typing import Optional

from pydantic import BaseModel, Field

from core.analytics import build_market_stats, latest_rsi
from core.domain.entities import DailyPrice, DailySentiment
from core.market.assets import Asset

# Key order of the market and sentiment blocks as the personas receive them. JSONB
# reorders object keys, so a rebuild from a stored payload restores this order.
MARKET_KEYS: tuple[str, ...] = (
    "date", "close", "price_change_24h_pct", "price_change_7d_pct", "rsi", "volatility", "vol_regime",
)
SENTIMENT_KEYS: tuple[str, ...] = ("overall", "trader", "asset", "fed", "politics")
# Runs stored before the two-layer split (2026-11) carry the asset aspect as "bitcoin".
LEGACY_SENTIMENT_KEYS: tuple[str, ...] = ("overall", "trader", "bitcoin", "fed", "politics")


class MarketItem(BaseModel):
    """One X post or news item the day's paper was written from (optional, for the API)."""

    source: str
    title: str = ""
    url: str = ""
    published_at: Optional[str] = None
    snippet: str = ""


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
    items: list[MarketItem] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)

    @property
    def missing_sections(self) -> list[str]:
        return sorted(k for k, v in (self.digest or {}).items() if v is None)


def market_block(day: date, prices: list[DailyPrice], price_decimals: int = 2) -> tuple[dict, float] | None:
    """Market snapshot for ``day`` from stored closes up to and including it; None = no close.

    ``price_decimals`` comes from the asset registry (2 for BTC, 4 for STRK)."""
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


def sentiment_keys_of(stored: dict) -> tuple[str, ...]:
    """The key set a stored sentiment block was written with (compat reader for old rows)."""
    return LEGACY_SENTIMENT_KEYS if "bitcoin" in stored and "asset" not in stored else SENTIMENT_KEYS


def in_order(stored: dict, keys: tuple[str, ...]) -> dict:
    """``stored`` with ``keys`` first in that order, then anything else as stored."""
    return {**{k: stored[k] for k in keys if k in stored}, **{k: v for k, v in stored.items() if k not in keys}}


__all__ = [
    "LEGACY_SENTIMENT_KEYS", "MARKET_KEYS", "SENTIMENT_KEYS", "MarketDay", "MarketItem",
    "in_order", "market_block", "sentiment_block", "sentiment_keys_of",
]
