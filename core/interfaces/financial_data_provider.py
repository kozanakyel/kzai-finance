"""Abstract financial data provider interface + OHLCVBar schema.

All concrete providers (Binance, yfinance, CCXT) implement IFinancialDataProvider.
Callers always pass Binance-format symbols (e.g. "BTCUSDT"). Each provider's
normalize_symbol() converts internally.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import datetime
from typing import Optional

from pydantic import BaseModel

# ── Canonical symbol mapping tables ─────────────────────────────────────────

BINANCE_TO_YAHOO: dict[str, str] = {
    "BTCUSDT": "BTC-USD",
    "ETHUSDT": "ETH-USD",
    "SOLUSDT": "SOL-USD",
    "BNBUSDT": "BNB-USD",
    "XRPUSDT": "XRP-USD",
    "ADAUSDT": "ADA-USD",
    "DOGEUSDT": "DOGE-USD",
    "AVAXUSDT": "AVAX-USD",
    "DOTUSDT": "DOT-USD",
    "LINKUSDT": "LINK-USD",
    "LTCUSDT": "LTC-USD",
    "MATICUSDT": "MATIC-USD",
    "UNIUSDT": "UNI-USD",
    "ATOMUSDT": "ATOM-USD",
    "NEARUSDT": "NEAR-USD",
    "PAXGUSDT": "PAXG-USD",
}

BINANCE_TO_CCXT: dict[str, str] = {
    "BTCUSDT": "BTC/USDT",
    "ETHUSDT": "ETH/USDT",
    "SOLUSDT": "SOL/USDT",
    "BNBUSDT": "BNB/USDT",
    "XRPUSDT": "XRP/USDT",
    "ADAUSDT": "ADA/USDT",
    "DOGEUSDT": "DOGE/USDT",
    "AVAXUSDT": "AVAX/USDT",
    "DOTUSDT": "DOT/USDT",
    "LINKUSDT": "LINK/USDT",
    "LTCUSDT": "LTC/USDT",
    "MATICUSDT": "MATIC/USDT",
    "UNIUSDT": "UNI/USDT",
    "ATOMUSDT": "ATOM/USDT",
    "NEARUSDT": "NEAR/USDT",
    "PAXGUSDT": "PAXG/USDT",
}


def binance_to_yahoo(symbol: str) -> str:
    """Convert Binance symbol to Yahoo Finance format. E.g. BTCUSDT -> BTC-USD."""
    if symbol in BINANCE_TO_YAHOO:
        return BINANCE_TO_YAHOO[symbol]
    if symbol.endswith("USDT"):
        return symbol[:-4] + "-USD"
    if symbol.endswith("BTC"):
        return symbol[:-3] + "-BTC"
    return symbol


def binance_to_ccxt(symbol: str) -> str:
    """Convert Binance symbol to CCXT universal format. E.g. BTCUSDT -> BTC/USDT."""
    if symbol in BINANCE_TO_CCXT:
        return BINANCE_TO_CCXT[symbol]
    if symbol.endswith("USDT"):
        return symbol[:-4] + "/USDT"
    if symbol.endswith("BTC"):
        return symbol[:-3] + "/BTC"
    return symbol


# ── Normalized OHLCV data model ──────────────────────────────────────────────

class OHLCVBar(BaseModel):
    """Single OHLCV bar — normalized output for ALL providers.

    buy_volume, sell_volume, buy_sell_ratio are None when the provider does not
    supply taker-side volume (yfinance, basic CCXT). PriceAgent defaults these
    to neutral values (buy_sell_ratio=1.0) when aggregating to DailyPrice.
    """

    timestamp: datetime
    open: float
    high: float
    low: float
    close: float
    volume: float                     # base asset volume (e.g., BTC for BTC-USD)
    quote_volume: float               # quote asset volume (e.g., USD equivalent)
    buy_volume: Optional[float] = None
    sell_volume: Optional[float] = None
    buy_sell_ratio: Optional[float] = None
    num_trades: Optional[int] = None
    provider: str                     # "binance" | "yfinance" | "ccxt"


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

    @property
    @abstractmethod
    def supports_buy_sell_split(self) -> bool:
        """True only for Binance (taker buy/sell volume is available)."""
        ...
