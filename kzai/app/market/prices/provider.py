"""Abstract financial data provider interface + OHLCVBar schema.

All concrete providers implement IFinancialDataProvider.
Callers always pass Binance-format symbols (e.g. "BTCUSDT"). Each provider's
normalize_symbol() converts internally.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import datetime
from typing import Optional

from pydantic import BaseModel


def binance_to_yahoo(symbol: str) -> str:
    """Convert Binance symbol to Yahoo Finance format. E.g. BTCUSDT -> BTC-USD."""
    if symbol.endswith("USDT"):
        return symbol[:-4] + "-USD"
    return symbol


def binance_to_ccxt(symbol: str) -> str:
    """Convert Binance symbol to CCXT universal format. E.g. BTCUSDT -> BTC/USDT."""
    if symbol.endswith("USDT"):
        return symbol[:-4] + "/USDT"
    return symbol


# ── Normalized OHLCV data model ──────────────────────────────────────────────

class OHLCVBar(BaseModel):
    """Single OHLCV bar — normalized output for ALL providers.

    Taker-split fields (buy/sell volume, buy_sell_ratio) were removed
    2026-08-15: only Binance exposed them, so the column encoded provider
    identity rather than market behavior.
    """

    timestamp: datetime
    open: float
    high: float
    low: float
    close: float
    volume: float                     # base asset volume, in coins
    quote_volume: float               # quote asset volume (e.g., USD equivalent)
    num_trades: Optional[int] = None
    provider: str                     # "yfinance" | "treg_tiingo" | "treg_twelvedata" | "ccxt_*"


# ── Abstract provider interface ──────────────────────────────────────────────

class IFinancialDataProvider(ABC):
    """Common interface for all financial OHLCV data sources.

    All methods accept Binance-format symbols (e.g. "BTCUSDT") as input.
    Concrete implementations convert internally via normalize_symbol().
    """

    @abstractmethod
    async def get_ohlcv(
        self,
        symbol: str,
        interval: str,
        start: datetime,
        end: Optional[datetime] = None,
    ) -> list[OHLCVBar]:
        """Fetch OHLCV bars for the given symbol and time range.

        Args:
            symbol: Binance-format trading pair (e.g., "BTCUSDT").
            interval: Bar interval string. "1h" for hourly, "1d" for daily.
            start: Inclusive start datetime.
            end: Exclusive end datetime (None = now).

        Returns:
            List of OHLCVBar objects sorted by timestamp ascending.
        """
        ...

    @abstractmethod
    def normalize_symbol(self, symbol: str) -> str:
        """Convert from Binance symbol format to provider-native format."""
        ...

    @property
    @abstractmethod
    def provider_name(self) -> str:
        """Identifier string used in OHLCVBar.provider and logging."""
        ...

