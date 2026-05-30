"""CCXT multi-exchange data provider — production-grade, 100+ exchanges supported."""
from __future__ import annotations

import asyncio
from datetime import datetime, timezone
from typing import Optional

from core.interfaces.financial_data_provider import (
    IFinancialDataProvider,
    OHLCVBar,
    binance_to_ccxt,
)

_CCXT_INTERVAL_MAP: dict[str, str] = {
    "1m": "1m",
    "3m": "3m",
    "5m": "5m",
    "15m": "15m",
    "30m": "30m",
    "1h": "1h",
    "2h": "2h",
    "4h": "4h",
    "6h": "6h",
    "8h": "8h",
    "12h": "12h",
    "1d": "1d",
    "3d": "3d",
    "1w": "1w",
    "1M": "1M",
}

_FETCH_LIMIT = 500


class CCXTDataProvider(IFinancialDataProvider):
    """Wraps ccxt (sync) for multi-exchange OHLCV fetching via asyncio.to_thread().

    Default exchange is Binance public endpoints (no API key required).
    buy_volume / sell_volume are not available from standard CCXT OHLCV endpoints.
    """

    def __init__(self, exchange_id: str = "binance") -> None:
        self._exchange_id = exchange_id
        self._exchange = None  # lazy-initialized in _get_exchange()

    def _get_exchange(self):
        if self._exchange is None:
            try:
                import ccxt
            except ImportError as exc:
                raise ImportError(
                    "ccxt is not installed. Run: pip install ccxt>=4.3.0"
                ) from exc
            cls = getattr(ccxt, self._exchange_id)
            self._exchange = cls({"enableRateLimit": True})
        return self._exchange

    @property
    def provider_name(self) -> str:
        return f"ccxt_{self._exchange_id}"

    @property
    def supports_buy_sell_split(self) -> bool:
        return False

    def normalize_symbol(self, symbol: str) -> str:
        return binance_to_ccxt(symbol.strip().upper())

    async def get_ohlcv(
        self,
        symbol: str,
        interval: str,
        start: datetime,
        end: Optional[datetime] = None,
    ) -> list[OHLCVBar]:
        return await asyncio.to_thread(
            self._fetch_sync, symbol, interval, start, end
        )

    def _fetch_sync(
        self,
        symbol: str,
        interval: str,
        start: datetime,
        end: Optional[datetime],
    ) -> list[OHLCVBar]:
        exchange = self._get_exchange()
        ccxt_symbol = self.normalize_symbol(symbol)
        ccxt_interval = _CCXT_INTERVAL_MAP.get(interval, interval)

        since_ms = int(start.replace(tzinfo=timezone.utc).timestamp() * 1000)
        end_ms = int(end.replace(tzinfo=timezone.utc).timestamp() * 1000) if end else None

        all_raw: list[list] = []
        while True:
            batch = exchange.fetch_ohlcv(
                ccxt_symbol, ccxt_interval, since=since_ms, limit=_FETCH_LIMIT
            )
            if not batch:
                break
            all_raw.extend(batch)
            if len(batch) < _FETCH_LIMIT:
                break
            since_ms = batch[-1][0] + 1
            if end_ms and since_ms > end_ms:
                break

        bars = [self._to_ohlcv_bar(row) for row in all_raw]
        if end_ms:
            bars = [b for b in bars if int(b.timestamp.replace(tzinfo=timezone.utc).timestamp() * 1000) <= end_ms]
        return sorted(bars, key=lambda b: b.timestamp)

    def _to_ohlcv_bar(self, row: list) -> OHLCVBar:
        ts_ms: int = row[0]
        volume = float(row[5]) if len(row) > 5 else 0.0
        return OHLCVBar(
            timestamp=datetime.fromtimestamp(ts_ms / 1000),
            open=float(row[1]),
            high=float(row[2]),
            low=float(row[3]),
            close=float(row[4]),
            volume=volume,
            quote_volume=volume,  # approximate; CCXT basic OHLCV has no quote vol
            buy_volume=None,
            sell_volume=None,
            buy_sell_ratio=None,
            num_trades=None,
            provider=self.provider_name,
        )
