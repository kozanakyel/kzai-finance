"""Price, candles and indicators, with a ladder of sources so one dead API never blinds a desk.

Candles: Binance first, then Yahoo Finance (``BTC-USD``), then Tiingo and Twelve Data through Treg.
The two Treg rungs draw on free trial pools of 20 calls a day that KZAI shares, so they come last
and ask for cached answers. A rung that fails or answers nothing hands over to the next; the Datum
names the rung that served and lists the ones that failed. The quote: CoinGecko, then Binance's
24-hour ticker.

``fetch_candles`` stays Binance only, as other modules import it for comparisons that need Binance
itself (the Coinbase premium is Coinbase against Binance).
"""
from __future__ import annotations

import asyncio
import math
from datetime import datetime, timedelta, timezone
from typing import Any, Literal

from app.config.settings import settings
from app.evidence.log import Datum
from app.infra import http
from app.infra.treg import TregService
from app.sources.cache import HOURLY, source
from app.sources.indicators import ema, percent_change, realized_volatility, rsi, sma
from app.sources.series import summarize
from app.shared.errors import ExternalAPIError, MissingKeyError

BINANCE_SPOT = "https://data-api.binance.vision/api/v3"
Interval = Literal["15m", "1h", "4h", "1d", "1w"]
INTERVALS = ("15m", "1h", "4h", "1d", "1w")
_SECONDS = {"15m": 900, "1h": 3600, "4h": 14400, "1d": 86400, "1w": 604800}
_YAHOO = {"15m": "15m", "1h": "1h", "1d": "1d", "1w": "1wk"}             # Yahoo has no 4-hour candle
_TIINGO = {"15m": "15min", "1h": "1hour", "4h": "4hour", "1d": "1day"}  # Tiingo has no weekly candle
_TWELVE = {"15m": "15min", "1h": "1h", "4h": "4h", "1d": "1day", "1w": "1week"}
_QUOTES = ("USDT", "USDC", "FDUSD", "BTC", "ETH")
# How many candles a run fetches per interval, so every tool and chart shares one fetch.
STANDARD_LIMIT = {"15m": 192, "1h": 168, "4h": 180, "1d": 400, "1w": 260}


def pair(symbol: str) -> str:
    """``btc`` or ``BTCUSDT`` -> ``BTCUSDT``; a pair with its own quote (``ETHBTC``) stays as it is."""
    text = symbol.upper().replace("-", "").replace("/", "")
    for quote in _QUOTES:
        if text.endswith(quote) and len(text) - len(quote) >= 3:
            return text
    return f"{text}USDT"


def split(symbol: str) -> tuple[str, str]:
    """``BTCUSDT`` -> (``BTC``, ``USD``): the base and the quote as the other venues name them."""
    text = pair(symbol)
    for quote in _QUOTES:
        if text.endswith(quote) and len(text) - len(quote) >= 3:
            base = text[: -len(quote)]
            return base, ("USD" if quote in ("USDT", "USDC", "FDUSD") else quote)
    return text, "USD"


def _iso(ts: datetime) -> str:
    return ts.astimezone(timezone.utc).isoformat()


async def fetch_candles(symbol: str, interval: str, limit: int) -> list[dict[str, Any]]:
    """Binance spot candles, oldest first: ``{time, open, high, low, close, volume}``. Binance only."""
    rows = await http.get_json(f"{BINANCE_SPOT}/klines", params={"symbol": pair(symbol), "interval": interval,
                                                                "limit": min(int(limit), 1000)})
    return [{"time": datetime.fromtimestamp(int(r[0]) / 1000, tz=timezone.utc).isoformat(), "open": float(r[1]),
             "high": float(r[2]), "low": float(r[3]), "close": float(r[4]), "volume": float(r[5])} for r in rows]


def clean(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Keep finite, positive candles, one per time, oldest first."""
    good = {}
    for r in rows:
        values = [r.get(k) for k in ("open", "high", "low", "close")]
        if all(isinstance(v, (int, float)) and math.isfinite(v) and v > 0 for v in values):
            good[r["time"]] = r
    return [good[t] for t in sorted(good)]


def _yahoo_sync(ticker: str, interval: str, start: datetime) -> list[dict[str, Any]]:
    import yfinance as yf

    history = yf.Ticker(ticker).history(start=start.date().isoformat(), interval=interval, auto_adjust=False)
    rows = []
    for index, r in history.iterrows():
        ts = index.to_pydatetime()
        ts = ts.replace(tzinfo=timezone.utc) if ts.tzinfo is None else ts
        rows.append({"time": _iso(ts), "open": float(r["Open"]), "high": float(r["High"]), "low": float(r["Low"]),
                     "close": float(r["Close"]), "volume": float(r.get("Volume") or 0.0)})
    return rows


async def yahoo_candles(symbol: str, interval: str, limit: int) -> list[dict[str, Any]]:
    if interval not in _YAHOO:
        raise ExternalAPIError(f"Yahoo Finance has no {interval} candles")
    base, quote = split(symbol)
    start = datetime.now(timezone.utc) - timedelta(seconds=_SECONDS[interval] * (limit + 2))
    rows = await asyncio.to_thread(_yahoo_sync, f"{base}-{quote}", _YAHOO[interval], start)
    return rows[-limit:]


def parse_tiingo(data: Any) -> list[dict[str, Any]]:
    """Tiingo crypto prices: ``[{"ticker", "priceData": [{"date", "open", ...}]}]``."""
    if not isinstance(data, list) or not data or not isinstance(data[0], dict):
        raise ExternalAPIError("Tiingo answered without prices")
    return [{"time": _iso(datetime.fromisoformat(str(p["date"]).replace("Z", "+00:00"))), "open": float(p["open"]),
             "high": float(p["high"]), "low": float(p["low"]), "close": float(p["close"]),
             "volume": float(p.get("volume") or 0.0)} for p in data[0].get("priceData") or []]


def parse_twelvedata(data: Any) -> list[dict[str, Any]]:
    """Twelve Data time series: ``{"values": [{"datetime", "open", ...}], "status": "ok"}``, newest
    first. An HTTP 200 with ``status: error`` is a failure. Crypto comes without volume."""
    if not isinstance(data, dict) or data.get("status") != "ok":
        message = data.get("message") if isinstance(data, dict) else None
        raise ExternalAPIError(f"Twelve Data refused: {message or 'no values'}"[:200])
    rows = []
    for v in data.get("values") or []:
        text = str(v["datetime"])
        ts = datetime.fromisoformat(text if "T" in text or " " in text else f"{text}T00:00:00")
        rows.append({"time": _iso(ts.replace(tzinfo=timezone.utc)), "open": float(v["open"]), "high": float(v["high"]),
                     "low": float(v["low"]), "close": float(v["close"]), "volume": None})
    return rows[::-1]


async def tiingo_candles(symbol: str, interval: str, limit: int) -> list[dict[str, Any]]:
    if interval not in _TIINGO:
        raise ExternalAPIError(f"Tiingo has no {interval} candles")
    base, quote = split(symbol)
    start = datetime.now(timezone.utc) - timedelta(seconds=_SECONDS[interval] * (limit + 1))
    call = await TregService().call("tiingo.crypto.prices", method="GET", max_cost_usd=0.001, live=False, params={
        "tickers": f"{base}{quote}".lower(), "resampleFreq": _TIINGO[interval], "startDate": start.date().isoformat()})
    if not call.ok:
        raise ExternalAPIError(f"Tiingo via Treg: HTTP {call.status_code} {(call.error or '')[:120]}")
    return parse_tiingo(call.data)[-limit:]


async def twelvedata_candles(symbol: str, interval: str, limit: int) -> list[dict[str, Any]]:
    base, quote = split(symbol)
    call = await TregService().call("twelvedata.time-series", method="GET", max_cost_usd=0.001, live=False, params={
        "symbol": f"{base}/{quote}", "interval": _TWELVE[interval], "outputsize": str(min(limit, 5000)), "timezone": "UTC"})
    if not call.ok:
        raise ExternalAPIError(f"Twelve Data via Treg: HTTP {call.status_code} {(call.error or '')[:120]}")
    return parse_twelvedata(call.data)


async def _binance_rung(symbol: str, interval: str, limit: int) -> list[dict[str, Any]]:
    return await fetch_candles(symbol, interval, limit)


RUNGS = (
    ("Binance", _binance_rung, lambda s: f"https://www.binance.com/en/trade/{split(s)[0]}_{pair(s)[len(split(s)[0]):]}"),
    ("Yahoo Finance", yahoo_candles, lambda s: f"https://finance.yahoo.com/quote/{split(s)[0]}-{split(s)[1]}/"),
    ("Tiingo via Treg", tiingo_candles, lambda s: "https://www.tiingo.com/"),
    ("Twelve Data via Treg", twelvedata_candles, lambda s: "https://twelvedata.com/"),
)


TREG_COINS = ("BTC", "ETH")     # the shared trial pools are spent only on coins Kirke writes about


async def ladder(symbol: str, interval: str, limit: int) -> tuple[str, str, list[dict[str, Any]], list[str]]:
    """The first rung that answers with candles: ``(provider, url, candles, failures)``."""
    failures: list[str] = []
    for name, fetch, link in RUNGS:
        if "Treg" in name and split(symbol) not in ((coin, "USD") for coin in TREG_COINS):
            continue
        try:
            rows = clean(await fetch(symbol, interval, limit))
        except Exception as exc:  # noqa: BLE001 - the next rung takes over
            failures.append(f"{name}: {type(exc).__name__}: {exc}"[:200])
            continue
        if rows:
            return name, link(symbol), rows, failures
        failures.append(f"{name}: no candles")
    raise ExternalAPIError("no price source answered: " + "; ".join(failures))


@source(ttl=HOURLY)
async def candles(symbol: str = "BTC", interval: str = "1d", limit: int = 400) -> Datum:
    """Candles, oldest first, from the first source of the ladder that answers. Times are UTC; each
    candle opens at ``time``."""
    if interval not in INTERVALS:
        raise ValueError(f"interval must be one of {', '.join(INTERVALS)}")
    provider, url, rows, failures = await ladder(symbol, interval, int(limit))
    return Datum(provider, url, {"symbol": pair(symbol), "interval": interval, "provider": provider,
                                 "failed_sources": failures, "candles": rows})


async def standard_candles(symbol: str = "BTC", interval: str = "1d") -> Datum:
    """The interval's standard fetch (``STANDARD_LIMIT``): every tool and chart asks for the same
    candles, so a run fetches them once."""
    if interval not in INTERVALS:
        raise ValueError(f"interval must be one of {', '.join(INTERVALS)}")
    return await candles(split(symbol)[0] if pair(symbol).endswith("USDT") else pair(symbol), interval, STANDARD_LIMIT[interval])


def daily_closes(datum: Datum) -> list[tuple[str, float]]:
    """``(YYYY-MM-DD, close)`` pairs of a daily or weekly candles datum."""
    return [(c["time"][:10], c["close"]) for c in datum.data["candles"]]


@source(ttl=HOURLY)
async def quote(symbol: str = "BTC") -> Datum:
    """The current price with its 24-hour change: CoinGecko (market cap, rank, volume), else Binance's
    24-hour ticker."""
    failures = []
    if settings.coingecko_api_key:
        try:
            return await _coingecko(symbol)
        except Exception as exc:  # noqa: BLE001 - Binance takes over
            failures.append(f"CoinGecko: {type(exc).__name__}: {exc}"[:200])
    else:
        failures.append(str(MissingKeyError("COINGECKO_API_KEY")))
    t = await http.get_json(f"{BINANCE_SPOT}/ticker/24hr", params={"symbol": pair(symbol)})
    return Datum("Binance 24-hour ticker", f"https://www.binance.com/en/trade/{split(symbol)[0]}_USDT", {
        "symbol": pair(symbol), "price_usd": float(t["lastPrice"]), "change_24h_pct": round(float(t["priceChangePercent"]), 3),
        "high_24h": float(t["highPrice"]), "low_24h": float(t["lowPrice"]), "volume_24h_usd": round(float(t["quoteVolume"])),
        "as_of": datetime.fromtimestamp(int(t["closeTime"]) / 1000, tz=timezone.utc).isoformat(), "failed_sources": failures})


async def _coingecko(symbol: str) -> Datum:
    ticker = split(symbol)[0].lower()
    rows = await http.get_json("https://api.coingecko.com/api/v3/coins/markets", params={"vs_currency": "usd", "symbols": ticker},
                               headers={"x-cg-demo-api-key": settings.coingecko_api_key})
    if not rows:
        raise ExternalAPIError(f"CoinGecko has no coin with the symbol {symbol}")
    coin = max(rows, key=lambda c: c.get("market_cap") or 0)
    return Datum("CoinGecko", f"https://www.coingecko.com/en/coins/{coin['id']}", {
        "id": coin["id"], "symbol": coin["symbol"], "name": coin["name"], "price_usd": coin["current_price"],
        "market_cap_usd": coin["market_cap"], "market_cap_rank": coin["market_cap_rank"],
        "volume_24h_usd": coin["total_volume"], "change_24h_pct": coin["price_change_percentage_24h"],
        "high_24h": coin["high_24h"], "low_24h": coin["low_24h"], "all_time_high_usd": coin.get("ath"),
        "all_time_high_date": (coin.get("ath_date") or "")[:10] or None, "as_of": coin["last_updated"]})


def indicator_values(rows: list[dict[str, Any]]) -> dict[str, Any]:
    """RSI(14), SMA 20/50/200, EMA 20, changes over 1, 7 and 30 candles and the 30-candle realized
    volatility (annualized for daily candles) from candles, oldest first."""
    closes = [c["close"] for c in rows]
    last = closes[-1] if closes else None
    sma200 = sma(closes, 200)
    return {
        "candles": len(closes), "last_candle_time": rows[-1]["time"] if rows else None, "last_close": last,
        "rsi14": rsi(closes, 14), "sma20": sma(closes, 20), "sma50": sma(closes, 50), "sma200": sma200,
        "ema20": ema(closes, 20), "close_vs_sma200_pct": round((last / sma200 - 1) * 100, 2) if last and sma200 else None,
        "change_1_period_pct": percent_change(closes, 1), "change_7_periods_pct": percent_change(closes, 7),
        "change_30_periods_pct": percent_change(closes, 30), "volatility_30_periods_pct": realized_volatility(closes, 30),
    }


@source(ttl=HOURLY)
async def indicators(symbol: str = "BTC", interval: str = "1d") -> Datum:
    """Indicators over the standard candles of the interval; on daily candles also the 200-week
    average, the all-time high since the weekly series starts, and the RSI series of the last 60 days."""
    datum = await standard_candles(symbol, interval)
    rows = datum.data["candles"]
    data = {"symbol": datum.data["symbol"], "interval": interval, "provider": datum.data["provider"], **indicator_values(rows)}
    if interval == "1d":
        weekly = await standard_candles(symbol, "1w")
        weeks = weekly.data["candles"]
        closes = [c["close"] for c in weeks]
        top = max(weeks, key=lambda c: c["high"]) if weeks else None
        data["sma_200_week"] = sma(closes, 200)
        data["close_vs_sma_200_week_pct"] = (round((data["last_close"] / data["sma_200_week"] - 1) * 100, 2)
                                             if data["sma_200_week"] and data["last_close"] else None)
        if top:
            data["all_time_high"] = {"week_of": top["time"][:10], "high": top["high"], "since": weeks[0]["time"][:10],
                                     "last_close_below_it_pct": round((data["last_close"] / top["high"] - 1) * 100, 2)}
        all_closes = [c["close"] for c in rows]
        data["rsi14_last_60_days"] = [{"date": rows[i]["time"][:10], "value": rsi(all_closes[: i + 1], 14)}
                                      for i in range(max(0, len(rows) - 60), len(rows))]
        data["summary"] = summarize([(c["time"][:10], c["close"]) for c in rows], digits=2)
    return Datum(f"{datum.source}, calculated by Kirke", datum.url, data)
