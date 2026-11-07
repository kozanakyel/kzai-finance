"""ai.market — the market layer: prices, the daily newspaper, sentiment, and the
``MarketDay`` the crowd reads. Knows coins, never people.

    ai/market/news/      prices, the newspaper, sentiment (agents and prompts)
    ai/market/market_day.py   load_market_day(store, symbol, day) -> MarketDay | None
"""
from __future__ import annotations

from ai.market.market_day import LOOKBACK_DAYS, load_market_day

__all__ = ["LOOKBACK_DAYS", "load_market_day"]
