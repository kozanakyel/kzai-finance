"""Build the ``MarketDay`` for one symbol and one closed day from the stored inputs.

Cache-first and read-only: prices, the paper and the sentiment row are whatever the
daily steps stored (``scripts/daily_run.py``); nothing here fetches or calls a model.
"""
from __future__ import annotations

from datetime import date, timedelta

from app.market.market_day import digest_or_none
from app.market.ports import IMarketStore
from app.market.assets import get_asset
from app.market.market_day import MarketDay, market_block, sentiment_block
from app.shared.logger import get_logger

logger = get_logger(__name__)

LOOKBACK_DAYS = 40          # enough closes for RSI(14) and the vol regime


async def load_market_day(
    store: IMarketStore, symbol: str, day: date, lookback_days: int = LOOKBACK_DAYS,
) -> MarketDay | None:
    """The day's inputs as one contract, or None when the day has no stored close.

    Raises ``UnknownAssetError`` for a symbol the registry does not know.
    """
    asset = get_asset(symbol)
    warnings: list[str] = []

    prices = await store.fetch_prices(symbol, day - timedelta(days=lookback_days), day)
    built = market_block(day, prices, asset.price_decimals)
    if built is None:
        logger.warning("market_day_no_close symbol=%s date=%s", symbol, day)
        return None
    market, close = built
    if market["rsi"] is None:
        warnings.append("RSI unavailable — fewer than 15 closes in the window")

    sentiments = await store.fetch_sentiments(symbol, day, day)
    sentiment = sentiment_block(sentiments[-1] if sentiments else None)
    if not sentiments:
        warnings.append("No sentiment row for the day — sentiment fields are null")

    papers = await store.fetch_newspapers(symbol, day, day)
    digest = digest_or_none(papers[-1] if papers else None)
    if digest is None:
        warnings.append("No newspaper for the day — my_pages is null for everyone")
    else:
        missing = [k for k, v in digest.items() if v is None]
        if missing:
            warnings.append(f"Newspaper sections unavailable: {', '.join(sorted(missing))}")

    return MarketDay(
        symbol=symbol, date=day, asset=asset, close=close, prices=prices, market=market,
        digest=digest, sentiment=sentiment, sentiment_available=bool(sentiments), warnings=warnings,
    )


__all__ = ["LOOKBACK_DAYS", "load_market_day"]
