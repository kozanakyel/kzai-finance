"""CoinGecko's public market chart as hourly bars - a key-free rung of the price ladder.

``GET /coins/{id}/market_chart/range?vs_currency=usd&from=..&to=..`` answers ``prices:
[[ms, price], ...]``, one point an hour for a range of 2 to 90 days (probe from the
server, 2026-11-22: 25 points for 21 Nov, the last at 00:00 UTC on 22 Nov). A point is a
price at a moment, not a candle, so the bar for the hour that starts at ``h`` opens at the
point at ``h`` and closes at the point at ``h + 1``: the 23:00 bar closes on the midnight
point, the day's close. The demo key is sent when set; the public endpoint also answers
without one, rate limited.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Optional

import httpx

from app.config.settings import settings
from app.market.assets import get_asset, is_registered
from app.market.prices.provider import IFinancialDataProvider, OHLCVBar
from app.shared.errors import ExternalAPIError

RANGE_URL = "https://api.coingecko.com/api/v3/coins/{id}/market_chart/range"
TIMEOUT_S = 20.0


def bars_from_points(points: list[list[float]], start: datetime, end: Optional[datetime]) -> list[OHLCVBar]:
    """Hourly bars from consecutive price points, inside the caller's ``[start, end)``."""
    by_hour: dict[datetime, float] = {}
    for ms, price in points:
        if price is None or price <= 0:
            continue
        moment = datetime.fromtimestamp(ms / 1000, timezone.utc).replace(tzinfo=None)
        by_hour[moment.replace(minute=0, second=0, microsecond=0)] = float(price)   # the latest point in an hour wins
    hours = sorted(by_hour)
    bars: list[OHLCVBar] = []
    for opening, closing in zip(hours, hours[1:]):
        if closing - opening != timedelta(hours=1):
            continue                          # a missing point leaves a hole, never an invented bar
        if opening < start or (end is not None and opening >= end):
            continue
        o, c = by_hour[opening], by_hour[closing]
        bars.append(OHLCVBar(timestamp=opening, open=o, high=max(o, c), low=min(o, c), close=c,
                             volume=0.0, quote_volume=0.0, num_trades=None, provider="coingecko"))
    return bars


class CoinGeckoDataProvider(IFinancialDataProvider):
    """Hourly bars from CoinGecko's public market chart. Only ``1h`` is served."""

    def __init__(self, transport: Optional[httpx.AsyncBaseTransport] = None) -> None:
        self._transport = transport

    @property
    def provider_name(self) -> str:
        return "coingecko"

    def normalize_symbol(self, symbol: str) -> str:
        coin = get_asset(symbol).coingecko_id if is_registered(symbol) else None
        if not coin:
            raise ExternalAPIError(f"coingecko: no CoinGecko id registered for {symbol}")
        return coin

    async def get_ohlcv(self, symbol: str, interval: str, start: datetime,
                        end: Optional[datetime] = None) -> list[OHLCVBar]:
        if interval != "1h":
            raise ExternalAPIError(f"coingecko: interval {interval!r} not supported (1h)")
        coin = self.normalize_symbol(symbol)
        stop = end or datetime.utcnow()
        params = {"vs_currency": "usd",
                  "from": int(start.replace(tzinfo=timezone.utc).timestamp()),
                  # One hour past the window, so the last bar has its closing point.
                  "to": int((stop + timedelta(hours=1, minutes=5)).replace(tzinfo=timezone.utc).timestamp())}
        headers = {"x-cg-demo-api-key": settings.coingecko_api_key} if settings.coingecko_api_key else {}
        async with httpx.AsyncClient(timeout=TIMEOUT_S, transport=self._transport) as client:
            response = await client.get(RANGE_URL.format(id=coin), params=params, headers=headers)
        if response.status_code != 200:
            raise ExternalAPIError(f"coingecko: http {response.status_code}: {response.text[:120]}")
        return bars_from_points(response.json().get("prices") or [], start, end)


__all__ = ["CoinGeckoDataProvider", "bars_from_points"]
