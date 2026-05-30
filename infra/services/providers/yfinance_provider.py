"""Yahoo Finance data provider — no API key, works in all sandbox environments."""
from __future__ import annotations

import asyncio
from datetime import datetime, timedelta
from typing import Optional

from core.interfaces.financial_data_provider import (
    IFinancialDataProvider,
    OHLCVBar,
    binance_to_yahoo,
)

# yfinance interval mapping from Binance format
_YF_INTERVAL_MAP: dict[str, str] = {
    "1m": "1m",
    "3m": "2m",
    "5m": "5m",
    "15m": "15m",
    "30m": "30m",
    "1h": "1h",
    "2h": "2h",
    "4h": "4h",
    "6h": "1h",   # best approximation
    "8h": "1h",
    "12h": "1h",
    "1d": "1d",
    "3d": "5d",
    "1w": "1wk",
    "1M": "1mo",
}


class YFinanceDataProvider(IFinancialDataProvider):
    """Wraps yfinance for sandbox-safe OHLCV fetching.

    buy_volume, sell_volume, and buy_sell_ratio are always None (yfinance does
    not provide taker-side volume). PriceAgent treats None buy_sell_ratio as
    neutral (1.0) when computing DailyPrice.
    """

    @property
    def provider_name(self) -> str:
        return "yfinance"

    @property
    def supports_buy_sell_split(self) -> bool:
        return False

    def normalize_symbol(self, symbol: str) -> str:
        return binance_to_yahoo(symbol.strip().upper())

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
        try:
            import yfinance as yf
        except ImportError as exc:
            raise ImportError(
                "yfinance is not installed. Run: pip install yfinance>=0.2.40"
            ) from exc

        yf_symbol = self.normalize_symbol(symbol)
        yf_interval = _YF_INTERVAL_MAP.get(interval, interval)

        # yfinance end is exclusive; add one day to include end_date
        end_dt = (end or datetime.utcnow()) + timedelta(days=1)

        df = yf.download(
            tickers=yf_symbol,
            start=start.strftime("%Y-%m-%d"),
            end=end_dt.strftime("%Y-%m-%d"),
            interval=yf_interval,
            progress=False,
            auto_adjust=True,
            multi_level_column=False,
        )

        if df is None or df.empty:
            return []

        bars: list[OHLCVBar] = []
        for ts, row in df.iterrows():
            # pandas Timestamp → datetime
            if hasattr(ts, "to_pydatetime"):
                bar_ts = ts.to_pydatetime()
                if bar_ts.tzinfo is not None:
                    bar_ts = bar_ts.replace(tzinfo=None)
            else:
                bar_ts = datetime.fromisoformat(str(ts))

            volume = float(row.get("Volume", 0) or 0)
            bars.append(
                OHLCVBar(
                    timestamp=bar_ts,
                    open=float(row.get("Open", 0) or 0),
                    high=float(row.get("High", 0) or 0),
                    low=float(row.get("Low", 0) or 0),
                    close=float(row.get("Close", 0) or 0),
                    volume=volume,
                    quote_volume=volume,  # yfinance volume is in base currency; approximate
                    buy_volume=None,
                    sell_volume=None,
                    buy_sell_ratio=None,
                    num_trades=None,
                    provider=self.provider_name,
                )
            )

        return sorted(bars, key=lambda b: b.timestamp)
