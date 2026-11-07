"""Tiingo crypto OHLCV through Treg (``tiingo.crypto.prices``) - first fallback after Yahoo.

Probe 2026-11-07: ``GET /call/tiingo.crypto.prices?tickers=btcusd&resampleFreq=1hour
&startDate=..&endDate=..`` answers ``[{ticker, baseCurrency, quoteCurrency, priceData:
[{date, open, high, low, close, volume, volumeNotional, tradesDone}]}]``; several tickers
may share one call. ``endDate`` is inclusive at 00:00 of that day, so the caller's
exclusive ``end`` is enforced client-side. $0 on Treg's key, 20 calls per team per day.
"""
from __future__ import annotations

from datetime import datetime
from typing import Any, Optional

from app.infra.prices.treg_prices import (
    TregPriceProvider,
    clean_bars,
    split_symbol,
    to_naive_utc,
)
from app.market.assets import get_asset, is_registered
from app.market.prices.provider import OHLCVBar
from app.shared.errors import ExternalAPIError

ENDPOINT = "tiingo.crypto.prices"
_RESAMPLE = {"1h": "1hour", "1d": "1day"}


class TregTiingoCryptoProvider(TregPriceProvider):
    @property
    def provider_name(self) -> str:
        return "treg_tiingo"

    def normalize_symbol(self, symbol: str) -> str:
        if is_registered(symbol):
            return get_asset(symbol).tiingo_pair
        base, quote = split_symbol(symbol)
        return f"{base}{quote}".lower()          # STRKUSDT -> strkusd

    async def get_ohlcv(self, symbol: str, interval: str, start: datetime,
                        end: Optional[datetime] = None) -> list[OHLCVBar]:
        freq = _RESAMPLE.get(interval)
        if freq is None:
            raise ExternalAPIError(f"{self.provider_name}: interval {interval!r} not supported (1h, 1d)")
        pair = self.normalize_symbol(symbol)
        params = {"tickers": pair, "resampleFreq": freq, "startDate": start.date().isoformat()}
        if end is not None:
            params["endDate"] = end.date().isoformat()
        data = await self._fetch(ENDPOINT, params)
        return clean_bars(self.parse(data, pair), start, end)

    def parse(self, data: Any, pair: str) -> list[OHLCVBar]:
        bars: list[OHLCVBar] = []
        for series in data if isinstance(data, list) else []:
            if not isinstance(series, dict) or str(series.get("ticker", "")).lower() != pair:
                continue
            for row in series.get("priceData") or []:
                ts = to_naive_utc(row.get("date"))
                if ts is None:
                    continue
                bars.append(OHLCVBar(
                    timestamp=ts, open=float(row["open"]), high=float(row["high"]), low=float(row["low"]),
                    close=float(row["close"]), volume=float(row.get("volume") or 0.0),
                    quote_volume=float(row.get("volumeNotional") or 0.0),
                    num_trades=int(row["tradesDone"]) if row.get("tradesDone") is not None else None,
                    provider=self.provider_name,
                ))
        return bars
