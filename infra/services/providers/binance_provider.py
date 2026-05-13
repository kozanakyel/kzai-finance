"""Binance data provider — wraps BinanceService, returns normalized OHLCVBar list."""
from __future__ import annotations

import asyncio
from datetime import datetime
from typing import Optional

from core.interfaces.financial_data_provider import IFinancialDataProvider, OHLCVBar
from infra.services.binance_service import BinanceService


class BinanceDataProvider(IFinancialDataProvider):
    """Fetches hourly OHLCV from Binance with full buy/sell taker volume split."""

    def __init__(self, service: BinanceService | None = None) -> None:
        self._service = service or BinanceService()

    @property
    def provider_name(self) -> str:
        return "binance"

    @property
    def supports_buy_sell_split(self) -> bool:
        return True

    def normalize_symbol(self, symbol: str) -> str:
        # Binance already uses BTCUSDT format — no conversion needed
        return symbol.strip().upper()

    async def get_ohlcv(
        self,
        symbol: str,
        interval: str,
        start: datetime,
        end: Optional[datetime] = None,
    ) -> list[OHLCVBar]:
        binance_symbol = self.normalize_symbol(symbol)
        start_str = start.date().isoformat()
        end_str = end.date().isoformat() if end else None

        raw_klines = await asyncio.to_thread(
            self._service.get_historical_klines,
            symbol=binance_symbol,
            interval=interval,
            start_str=start_str,
            end_str=end_str,
        )
        return [self._to_ohlcv_bar(k) for k in raw_klines]

    def _to_ohlcv_bar(self, kline: list) -> OHLCVBar:
        """Convert a raw Binance kline list to OHLCVBar."""
        open_time_ms: int = kline[0]
        base_volume = float(kline[5])
        quote_volume = float(kline[7])
        buy_base_volume = float(kline[9])
        sell_base_volume = base_volume - buy_base_volume
        buy_sell_ratio = buy_base_volume / base_volume if base_volume > 0 else 0.5
        num_trades = int(kline[8]) if len(kline) > 8 else None

        return OHLCVBar(
            timestamp=datetime.fromtimestamp(open_time_ms / 1000),
            open=float(kline[1]),
            high=float(kline[2]),
            low=float(kline[3]),
            close=float(kline[4]),
            volume=base_volume,
            quote_volume=quote_volume,
            buy_volume=buy_base_volume,
            sell_volume=sell_base_volume,
            buy_sell_ratio=buy_sell_ratio,
            num_trades=num_trades,
            provider=self.provider_name,
        )
