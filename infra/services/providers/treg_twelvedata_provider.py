"""Twelve Data time series through Treg (``twelvedata.time-series``) - second fallback.

Probe 2026-11-07: ``BTC/USD``, ``ETH/USD`` and ``STRK/USD`` all answer (exchange
Binance, type "Digital Currency") at ``1h`` and ``1day``; ``start_date``/``end_date``
with ``timezone=UTC`` pass through; ``values`` is newest-first with string prices and
**no volume** (crypto rows carry only OHLC), so bars report ``volume=0.0``. A bad symbol
comes back as HTTP 200 with ``{"status": "error"}``. $0 on Treg's key, 20 calls a day.
"""
from __future__ import annotations

from datetime import datetime
from typing import Any, Optional

from core.exceptions.errors import ExternalAPIError
from core.interfaces.financial_data_provider import OHLCVBar
from infra.services.providers.treg_prices import TregPriceProvider, clean_bars, split_symbol, to_naive_utc

ENDPOINT = "twelvedata.time-series"
_INTERVAL = {"1h": "1h", "1d": "1day"}
_OUTPUTSIZE = 5000


class TregTwelveDataProvider(TregPriceProvider):
    @property
    def provider_name(self) -> str:
        return "treg_twelvedata"

    def normalize_symbol(self, symbol: str) -> str:
        base, quote = split_symbol(symbol)
        return f"{base}/{quote}"                 # STRKUSDT -> STRK/USD

    async def get_ohlcv(self, symbol: str, interval: str, start: datetime,
                        end: Optional[datetime] = None) -> list[OHLCVBar]:
        td_interval = _INTERVAL.get(interval)
        if td_interval is None:
            raise ExternalAPIError(f"{self.provider_name}: interval {interval!r} not supported (1h, 1d)")
        params = {"symbol": self.normalize_symbol(symbol), "interval": td_interval, "timezone": "UTC",
                  "outputsize": str(_OUTPUTSIZE), "start_date": start.strftime("%Y-%m-%d %H:%M:%S")}
        if end is not None:
            params["end_date"] = end.strftime("%Y-%m-%d %H:%M:%S")
        data = await self._fetch(ENDPOINT, params)
        if isinstance(data, dict) and data.get("status") == "error":
            raise ExternalAPIError(f"{self.provider_name}: {data.get('code')} {str(data.get('message'))[:200]}")
        return clean_bars(self.parse(data), start, end)

    def parse(self, data: Any) -> list[OHLCVBar]:
        values = data.get("values") if isinstance(data, dict) else None
        bars: list[OHLCVBar] = []
        for row in values or []:
            ts = to_naive_utc(row.get("datetime"))
            if ts is None:
                continue
            close = float(row["close"])
            volume = float(row.get("volume") or 0.0)
            bars.append(OHLCVBar(
                timestamp=ts, open=float(row["open"]), high=float(row["high"]), low=float(row["low"]),
                close=close, volume=volume, quote_volume=volume * close, num_trades=None,
                provider=self.provider_name,
            ))
        return bars
