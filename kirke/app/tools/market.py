"""The market tools every desk holds: the price now, candles and indicators.

Prices come down a ladder (Binance, Yahoo Finance, then Tiingo and Twelve Data through Treg), and
the evidence names the source that served. Candles are fetched once per run per interval and cut
to what the tool was asked for.
"""
from __future__ import annotations

from typing import Any

from pydantic_ai.toolsets import FunctionToolset

from app.evidence.log import Datum
from app.sources import prices
from app.sources.series import summarize
from app.tools.base import Ctx, failure, filed

MAX_CANDLES = 120


async def price_now(ctx: Ctx, symbol: str = "BTC") -> dict[str, Any]:
    """The current price of a coin in USD with its 24-hour change (%), 24-hour high and low and volume
    (USD); from CoinGecko also market cap, rank and the all-time high. Use it for "where is the price now".

    Args:
        symbol: the coin, e.g. BTC or ETH (default BTC).
    """
    return await filed(ctx, "Price", lambda: prices.quote(symbol.upper()))


async def _candles_view(symbol: str, interval: str, limit: int) -> Datum:
    datum = await prices.standard_candles(symbol, interval)
    rows = datum.data["candles"][-limit:]
    first, last = rows[0], rows[-1]
    data = {"symbol": datum.data["symbol"], "interval": interval, "provider": datum.data["provider"],
            "failed_sources": datum.data["failed_sources"], "n_candles": len(rows),
            "from": first["time"], "to": last["time"], "first_open": first["open"], "last_close": last["close"],
            "change_pct": round((last["close"] / first["open"] - 1) * 100, 2),
            "high": max(r["high"] for r in rows), "low": min(r["low"] for r in rows), "candles": rows,
            "note": "the last candle may still be open; times are UTC, each candle opens at its time"}
    if interval in ("1d", "1w"):
        data["summary"] = summarize(prices.daily_closes(datum))
    return Datum(datum.source, datum.url, data, kind="prices.candles")


async def candles(ctx: Ctx, interval: str = "1d", limit: int = 30, symbol: str = "BTC") -> dict[str, Any]:
    """Price candles (open, high, low, close in USD, volume), oldest first, and over the candles shown: the
    change from the first open to the last close (%), the high and the low. Daily and weekly candles also
    come with a summary of the close: a week, a month and a quarter before, the range and where the latest
    sits in it. The last candle may still be open.

    Args:
        interval: 15m, 1h, 4h, 1d or 1w (default 1d).
        limit: how many of the latest candles to show, at most 120 (default 30).
        symbol: the coin, e.g. BTC or ETH (default BTC).
    """
    if interval not in prices.INTERVALS:
        return failure("Candles", f"interval must be one of {', '.join(prices.INTERVALS)}")
    n = max(1, min(int(limit), MAX_CANDLES))
    return await filed(ctx, "Candles", lambda: _candles_view(symbol.upper(), interval, n))


async def indicators(ctx: Ctx, interval: str = "1d", symbol: str = "BTC") -> dict[str, Any]:
    """Technical indicators from the candles: RSI(14), simple averages of 20, 50 and 200 candles, the 20-candle
    exponential average, the close against the 200 average (%), changes over 1, 7 and 30 candles (%), and the
    30-candle volatility (standard deviation of moves, % per candle). On daily candles also the 200-week
    average, the all-time high and how far below it the close is, the RSI of the last 60 days and a summary.

    Args:
        interval: 15m, 1h, 4h, 1d or 1w (default 1d).
        symbol: the coin, e.g. BTC or ETH (default BTC).
    """
    if interval not in prices.INTERVALS:
        return failure("Indicators", f"interval must be one of {', '.join(prices.INTERVALS)}")
    return await filed(ctx, "Indicators", lambda: prices.indicators(symbol.upper(), interval))


toolset = FunctionToolset([price_now, candles, indicators])
