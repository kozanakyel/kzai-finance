"""Price, candles and indicators: CoinGecko for the quote, Binance for the candles."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Literal

from desk.config.settings import settings
from desk.evidence.log import Datum
from desk.infra import http
from desk.market.indicators import ema, percent_change, rsi, sma
from desk.shared.errors import ExternalAPIError, MissingKeyError

BINANCE_SPOT = "https://data-api.binance.vision/api/v3"
Interval = Literal["15m", "1h", "4h", "1d", "1w"]


def pair(symbol: str) -> str:
    """``btc`` or ``BTCUSDT`` -> ``BTCUSDT``."""
    base = symbol.upper()
    return f"{base[:-4] if base.endswith('USDT') else base}USDT"


async def fetch_candles(symbol: str, interval: str, limit: int) -> list[dict[str, Any]]:
    rows = await http.get_json(f"{BINANCE_SPOT}/klines", params={"symbol": pair(symbol), "interval": interval, "limit": limit})
    return [{"time": datetime.fromtimestamp(int(r[0]) / 1000, tz=timezone.utc).isoformat(), "open": float(r[1]),
             "high": float(r[2]), "low": float(r[3]), "close": float(r[4]), "volume": float(r[5])} for r in rows]


async def get_price(symbol: str = "BTC") -> Datum:
    """Current USD price, market cap, rank, 24h volume and 24h change for one coin."""
    if not settings.coingecko_api_key:
        raise MissingKeyError("COINGECKO_API_KEY")
    ticker = pair(symbol)[:-4].lower()
    url = "https://api.coingecko.com/api/v3/coins/markets"
    rows = await http.get_json(url, params={"vs_currency": "usd", "symbols": ticker},
                               headers={"x-cg-demo-api-key": settings.coingecko_api_key})
    if not rows:
        raise ExternalAPIError(f"CoinGecko has no coin with the symbol {symbol}")
    coin = max(rows, key=lambda c: c.get("market_cap") or 0)
    return Datum("CoinGecko", f"https://www.coingecko.com/en/coins/{coin['id']}", {
        "id": coin["id"], "symbol": coin["symbol"], "name": coin["name"], "price_usd": coin["current_price"],
        "market_cap_usd": coin["market_cap"], "market_cap_rank": coin["market_cap_rank"],
        "volume_24h_usd": coin["total_volume"], "change_24h_pct": coin["price_change_percentage_24h"],
        "high_24h": coin["high_24h"], "low_24h": coin["low_24h"], "last_updated": coin["last_updated"],
    })


async def get_klines(symbol: str = "BTC", interval: Interval = "1d", limit: int = 30) -> Datum:
    """Recent price candles for a coin listed on Binance."""
    candles = await fetch_candles(symbol, interval, limit)
    return Datum("Binance", f"https://www.binance.com/en/trade/{pair(symbol)[:-4]}_USDT",
                 {"symbol": pair(symbol), "interval": interval, "candles": candles})


async def calc_indicators(symbol: str = "BTC", interval: Interval = "1d") -> Datum:
    """RSI(14), SMA 20/50/200, EMA 20 and recent percentage changes from Binance candles."""
    candles = await fetch_candles(symbol, interval, 300)
    closes = [c["close"] for c in candles]
    return Datum("Binance, calculated by Kirke", f"https://www.binance.com/en/trade/{pair(symbol)[:-4]}_USDT", {
        "symbol": pair(symbol), "interval": interval, "candles": len(closes),
        "last_candle_time": candles[-1]["time"] if candles else None, "last_close": closes[-1] if closes else None,
        "rsi14": rsi(closes, 14), "sma20": sma(closes, 20), "sma50": sma(closes, 50), "sma200": sma(closes, 200),
        "ema20": ema(closes, 20), "change_1_period_pct": percent_change(closes, 1),
        "change_7_periods_pct": percent_change(closes, 7), "change_30_periods_pct": percent_change(closes, 30),
    })
