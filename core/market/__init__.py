"""core.market — the market layer's pure contracts: which assets exist and what one
market day looks like. Knows coins, never people. No I/O, no model calls.
"""
from __future__ import annotations

from core.market.assets import (
    ASSETS,
    Asset,
    all_assets,
    get_asset,
    is_registered,
    register_asset,
)
from core.market.market_day import (
    LEGACY_SENTIMENT_KEYS,
    MARKET_KEYS,
    SENTIMENT_KEYS,
    MarketDay,
    MarketItem,
    in_order,
    market_block,
    sentiment_block,
    sentiment_keys_of,
)

__all__ = [
    "ASSETS", "Asset", "all_assets", "get_asset", "is_registered", "register_asset",
    "LEGACY_SENTIMENT_KEYS", "MARKET_KEYS", "SENTIMENT_KEYS", "MarketDay", "MarketItem",
    "in_order", "market_block", "sentiment_block", "sentiment_keys_of",
]
