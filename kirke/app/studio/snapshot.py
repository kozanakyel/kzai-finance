"""The market at the start of the day, one line, fetched once per UTC day and kept in memory.

Every Studio turn carries it, so Kirke does not ask a desk for the price, Fear and Greed or funding just to
set the scene. It is a scene-setter, not a quote: for "where is it now" Kirke still calls the price tool.
"""
from __future__ import annotations

import asyncio
from datetime import datetime, timezone
from typing import Any

from app.sources import derivatives, prices, sentiment

_cache: dict[str, str] = {}
_lock = asyncio.Lock()


def _num(v: Any, nd: int = 0) -> str:
    try:
        return f"{float(v):,.{nd}f}"
    except (TypeError, ValueError):
        return "?"


async def _build() -> str | None:
    quote, fng, funding = await asyncio.gather(prices.quote("BTC"), sentiment.fear_greed(), derivatives.funding(30),
                                               return_exceptions=True)
    bits: list[str] = []
    if not isinstance(quote, BaseException):
        q = quote.data
        bits.append(f"BTC ${_num(q.get('price_usd'))} ({_num(q.get('change_24h_pct'), 2)}% in 24h, {quote.source})")
    if not isinstance(fng, BaseException):
        last = (fng.data.get("last_14_days") or [{}])[-1]
        bits.append(f"Fear and Greed {last.get('value', '?')} ({last.get('label', '?')}, {last.get('date', '?')})")
    if not isinstance(funding, BaseException):
        latest = funding.data.get("latest") or {}
        bits.append(f"Binance funding {latest.get('binance_pct', '?')}% per 8h ({latest.get('date', '?')})")
    if not bits:
        return None
    at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    return f"## Market at the start of the day (fetched {at}; call the price tool for now)\n" + "; ".join(bits) + "."


async def market_line(timeout_s: float = 10.0) -> str | None:
    """Today's line, from memory after the first turn of the UTC day; None when nothing could be fetched."""
    day = datetime.now(timezone.utc).date().isoformat()
    if day in _cache:
        return _cache[day]
    async with _lock:
        if day in _cache:
            return _cache[day]
        try:
            line = await asyncio.wait_for(_build(), timeout_s)
        except Exception:  # noqa: BLE001 - the turn goes on without the line
            return None
        if line:
            _cache.clear()
            _cache[day] = line
        return line
