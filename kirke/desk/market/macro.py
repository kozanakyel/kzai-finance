"""The macro backdrop: Yahoo Finance quotes and FRED series."""
from __future__ import annotations

import asyncio
from typing import Any

from desk.config.settings import settings
from desk.evidence.log import Datum
from desk.infra import http
from desk.shared.errors import ExternalAPIError, MissingKeyError

# The four tiles of the report's macro strip that come from Yahoo.
MACRO_SYMBOLS = {"DX-Y.NYB": "US dollar index", "^TNX": "US 10-year yield", "^GSPC": "S&P 500"}


def _quote(symbol: str) -> dict[str, Any]:
    import yfinance as yf

    history = yf.Ticker(symbol).history(period="3mo", interval="1d", auto_adjust=False)
    closes = [(index.date().isoformat(), float(value)) for index, value in history["Close"].dropna().items()]
    if not closes:
        raise ExternalAPIError(f"Yahoo Finance has no data for {symbol}")
    last_day, last = closes[-1]
    previous = closes[-2][1] if len(closes) > 1 else None
    return {"symbol": symbol, "price": round(last, 4), "market_day": last_day,
            "change_pct": round((last / previous - 1) * 100, 3) if previous else None,
            "change_30d_pct": round((last / closes[-22][1] - 1) * 100, 3) if len(closes) > 22 else None,
            "closes": [{"date": d, "close": round(c, 4)} for d, c in closes[-30:]]}


async def get_yahoo_quote(symbols: list[str]) -> Datum:
    """Latest daily close, daily change and the last 30 closes for market symbols such as
    ^GSPC (S&P 500), ^IXIC (Nasdaq), DX-Y.NYB (dollar index), ^TNX (10-year yield), GC=F (gold)."""
    results = await asyncio.gather(*[asyncio.to_thread(_quote, s) for s in symbols], return_exceptions=True)
    quotes = [r if isinstance(r, dict) else {"symbol": s, "error": str(r)} for s, r in zip(symbols, results)]
    if all("error" in q for q in quotes):
        raise ExternalAPIError(f"Yahoo Finance failed for {', '.join(symbols)}")
    return Datum("Yahoo Finance", f"https://finance.yahoo.com/quote/{symbols[0]}", {"quotes": quotes})


async def get_fred_series(series_id: str, limit: int = 12) -> Datum:
    """Latest values of a US economic series from FRED, newest first: DFF (fed funds rate),
    CPIAUCSL (CPI index), DGS10 (10-year yield), M2SL (money supply), UNRATE (unemployment)."""
    if not settings.fred_api_key:
        raise MissingKeyError("FRED_API_KEY")
    answer = await http.get_json("https://api.stlouisfed.org/fred/series/observations", params={
        "series_id": series_id, "api_key": settings.fred_api_key, "file_type": "json", "sort_order": "desc",
        "limit": limit})
    return Datum("FRED", f"https://fred.stlouisfed.org/series/{series_id}", {
        "series_id": series_id,
        "observations": [{"date": row["date"], "value": None if row["value"] == "." else float(row["value"])}
                         for row in answer["observations"]]})
