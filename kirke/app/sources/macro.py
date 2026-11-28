"""The macro backdrop: FRED series, Yahoo Finance histories, and Bitcoin against stocks, gold and the dollar.

FRED series lag their own way (Treasury yields a day or two, the broad dollar index about a week,
CPI a month and a half); every answer carries the date of its last value. Yahoo gives the last US
close. Bitcoin's closes come from the price ladder (``app/sources/prices.py``).
"""
from __future__ import annotations

import asyncio
import math
from datetime import date, timedelta

from app.config.settings import settings
from app.evidence.log import Datum
from app.infra import http
from app.sources import prices
from app.sources.cache import DAILY, HOURLY, source
from app.sources.series import Series, between, change, points, summarize
from app.shared.errors import ExternalAPIError, MissingKeyError

FRED = "https://api.stlouisfed.org/fred"
FRED_SERIES = {
    "DGS10": "US 10-year Treasury yield, %", "DGS2": "US 2-year Treasury yield, %", "DFF": "effective federal funds rate, %",
    "DFII10": "US 10-year real yield (TIPS), %", "T10Y2Y": "10-year minus 2-year Treasury yield, percentage points",
    "DTWEXBGS": "broad US dollar index (FRED, January 2006 = 100)", "CPIAUCSL": "US consumer price index",
    "VIXCLS": "VIX, S&P 500 implied volatility", "WALCL": "Federal Reserve total assets, USD millions",
    "M2SL": "US M2 money supply, USD billions", "UNRATE": "US unemployment rate, %",
    "BAMLH0A0HYM2": "US high-yield credit spread, percentage points", "NFCI": "Chicago Fed financial conditions index",
    "RRPONTSYD": "Fed overnight reverse repo, USD billions",
}
YAHOO_NAMES = {"^GSPC": "S&P 500", "^IXIC": "Nasdaq Composite", "GC=F": "gold (front-month future)",
               "DX-Y.NYB": "US dollar index (DXY)", "^TNX": "US 10-year yield (CBOE, %)", "^VIX": "VIX",
               "CL=F": "WTI crude oil (front-month future)", "BTC-USD": "Bitcoin (Yahoo)"}
MACRO_SYMBOLS = ("^GSPC", "^IXIC", "GC=F", "DX-Y.NYB", "^TNX")
ASSETS = (("Bitcoin", None), ("S&P 500", "^GSPC"), ("Nasdaq", "^IXIC"), ("gold", "GC=F"), ("US dollar index", "DX-Y.NYB"))


@source(ttl=DAILY)
async def fred_series(series_id: str, start: str | None = None, units: str = "lin") -> Datum:
    """A FRED series from ``start`` (default two years back), oldest first, with its summary.
    ``units``: ``lin`` for levels, ``pc1`` for the change from a year earlier (%)."""
    if not settings.fred_api_key:
        raise MissingKeyError("FRED_API_KEY")
    series_id = series_id.upper()
    begin = start or (date.today() - timedelta(days=760)).isoformat()
    params = {"api_key": settings.fred_api_key, "file_type": "json", "series_id": series_id}
    observations, meta = await asyncio.gather(
        http.get_json(f"{FRED}/series/observations", params={**params, "observation_start": begin, "units": units}),
        http.get_json(f"{FRED}/series", params=params))
    series: Series = [(o["date"], float(o["value"])) for o in observations.get("observations") or []
                      if o.get("value") not in (None, "", ".")]
    if not series:
        raise ExternalAPIError(f"FRED has no values for {series_id} since {begin}")
    info = (meta.get("seriess") or [{}])[0]
    return Datum("FRED", f"https://fred.stlouisfed.org/series/{series_id}", {
        "series_id": series_id, "title": info.get("title") or FRED_SERIES.get(series_id),
        "units": "percent change from a year earlier" if units == "pc1" else info.get("units"),
        "frequency": info.get("frequency"), "last_updated": info.get("last_updated"),
        "summary": summarize(series, digits=3), "series": points(series[-400:], 3)})


def _history_sync(symbol: str, period: str) -> list[tuple[str, float]]:
    import yfinance as yf

    history = yf.Ticker(symbol).history(period=period, interval="1d", auto_adjust=False)
    return [(index.date().isoformat(), float(value)) for index, value in history["Close"].dropna().items()]


@source(ttl=HOURLY)
async def yahoo_history(symbol: str, period: str = "2y") -> Datum:
    """Daily closes of a market symbol (^GSPC, ^IXIC, GC=F, DX-Y.NYB, ^TNX ...), oldest first, with a summary."""
    closes = await asyncio.to_thread(_history_sync, symbol, period)
    if not closes:
        raise ExternalAPIError(f"Yahoo Finance has no data for {symbol}")
    return Datum("Yahoo Finance", f"https://finance.yahoo.com/quote/{symbol}/", {
        "symbol": symbol, "name": YAHOO_NAMES.get(symbol, symbol), "summary": summarize(closes, digits=3),
        "series": points(closes[-400:], 3)})


def _series(datum: Datum) -> Series:
    return [(p["date"], p["value"]) for p in datum.data["series"]]


async def quotes(symbols: list[str]) -> Datum:
    """The latest close of each symbol and its change over a day, a week, a month and a year (%)."""
    results = await asyncio.gather(*[yahoo_history(s) for s in symbols], return_exceptions=True)
    rows = []
    for symbol, result in zip(symbols, results):
        if isinstance(result, BaseException):
            rows.append({"symbol": symbol, "error": f"{type(result).__name__}: {result}"[:200]})
            continue
        s = _series(result)
        last_day, last = s[-1]

        def back(days: int) -> float | None:
            target = (date.fromisoformat(last_day) - timedelta(days=days)).isoformat()
            earlier = [v for d, v in s if d <= target]
            return round((last / earlier[-1] - 1) * 100, 2) if earlier and earlier[-1] else None

        rows.append({"symbol": symbol, "name": YAHOO_NAMES.get(symbol, symbol), "last_close": round(last, 3),
                     "market_day": last_day, "change_1d_pct": round((last / s[-2][1] - 1) * 100, 2) if len(s) > 1 else None,
                     "change_7d_pct": back(7), "change_30d_pct": back(30), "change_365d_pct": back(365),
                     "percentile_in_two_years": result.data["summary"].get("percentile_in_window")})
    if all("error" in r for r in rows):
        raise ExternalAPIError(f"Yahoo Finance failed for {', '.join(symbols)}")
    return Datum("Yahoo Finance", f"https://finance.yahoo.com/quote/{symbols[0]}/", {"quotes": rows})


def _indexed(s: Series, start: str, end: str) -> Series:
    inside = between(s, start, end)
    if not inside or not inside[0][1]:
        return []
    base = inside[0][1]
    return [(d, round(v / base * 100, 3)) for d, v in inside]


def _correlation(a: Series, b: Series) -> tuple[float | None, int]:
    """Correlation of the daily moves of two series on the days both have (and the day before)."""
    da, db = dict(a), dict(b)
    common = sorted(set(da) & set(db))
    moves = [((da[y] / da[x] - 1), (db[y] / db[x] - 1)) for x, y in zip(common, common[1:]) if da[x] and db[x]]
    if len(moves) < 8:
        return None, len(moves)
    xs, ys = zip(*moves)
    mx, my = sum(xs) / len(xs), sum(ys) / len(ys)
    sx = math.sqrt(sum((x - mx) ** 2 for x in xs))
    sy = math.sqrt(sum((y - my) ** 2 for y in ys))
    if not sx or not sy:
        return None, len(moves)
    return round(sum((x - mx) * (y - my) for x, y in moves) / (sx * sy), 2), len(moves)


async def btc_vs_assets(start: str, end: str) -> Datum:
    """Bitcoin, the S&P 500, the Nasdaq, gold and the dollar over a window, each indexed to 100 on its
    first close in the window, with each one's change (%) and the correlation of its daily moves with
    Bitcoin's. Stocks close on weekdays only; Bitcoin every day."""
    btc, *others = await asyncio.gather(prices.standard_candles("BTC", "1d"),
                                        *[yahoo_history(symbol) for _, symbol in ASSETS[1:]], return_exceptions=True)
    if isinstance(btc, BaseException):
        raise btc
    raw = {"Bitcoin": prices.daily_closes(btc)}
    failed = []
    for (name, symbol), result in zip(ASSETS[1:], others):
        if isinstance(result, BaseException):
            failed.append(f"{name} ({symbol}): {type(result).__name__}")
        else:
            raw[name] = _series(result)
    assets = []
    for name, symbol in ASSETS:
        if name not in raw:
            continue
        indexed = _indexed(raw[name], start, end)
        if not indexed:
            failed.append(f"{name}: no closes in the window")
            continue
        moved = change(raw[name], start, end)
        corr, n = _correlation(between(raw["Bitcoin"], start, end), between(raw[name], start, end)) if name != "Bitcoin" else (None, 0)
        assets.append({"name": name, "symbol": symbol or "BTCUSDT", "source": btc.source if name == "Bitcoin" else "Yahoo Finance",
                       "first_day": indexed[0][0], "last_day": indexed[-1][0], "change_pct": moved["change_pct"] if moved else None,
                       "first_close": moved["start"] if moved else None, "last_close": moved["end"] if moved else None,
                       "low_indexed": min(v for _, v in indexed), "high_indexed": max(v for _, v in indexed),
                       "correlation_of_daily_moves_with_bitcoin": corr, "n_daily_moves_compared": n,
                       "series": points(indexed, 2)})
    if len(assets) < 2:
        raise ExternalAPIError("too few assets to compare: " + "; ".join(failed))
    return Datum(f"{btc.source} (Bitcoin) and Yahoo Finance", "https://finance.yahoo.com/markets/", {
        "start": start, "end": end, "note": "each series = 100 on its first close in the window",
        "summary": {a["name"]: a["change_pct"] for a in assets}, "failed": failed, "assets": assets})


async def rates_panel() -> Datum:
    """US rates and the dollar in one table: the 10-year and 2-year yields, the fed funds rate, the
    2-year minus fed funds gap (basis points; below zero the bond market expects cuts), the 10-year minus
    2-year curve, and the dollar index (Yahoo DXY, current) with the broad dollar (FRED, a week late)."""
    dgs10, dgs2, dff, dxy = await asyncio.gather(fred_series("DGS10"), fred_series("DGS2"), fred_series("DFF"),
                                                 yahoo_history("DX-Y.NYB"))
    s10, s2, sff = (_series(d) for d in (dgs10, dgs2, dff))
    ff = dict(sff)
    gap = [(d, round((v - ff[d]) * 100, 1)) for d, v in s2 if d in ff]
    curve = [(d, round((v - y2) * 100, 1)) for (d, v), y2 in ((p, dict(s2).get(p[0])) for p in s10) if y2 is not None]
    return Datum("FRED and Yahoo Finance", "https://fred.stlouisfed.org/series/DGS10", {
        "ten_year_yield_pct": dgs10.data["summary"], "two_year_yield_pct": dgs2.data["summary"],
        "fed_funds_pct": dff.data["summary"],
        "two_year_minus_fed_funds_bp": summarize(gap, digits=1) if gap else None,
        "ten_year_minus_two_year_bp": summarize(curve, digits=1) if curve else None,
        "dollar_index_dxy": dxy.data["summary"],
        "note": "below zero, the 2-year yield sits under the policy rate: the bond market expects cuts"})
