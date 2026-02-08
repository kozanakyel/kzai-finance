"""
Price Agent - Fetches and processes Bitcoin price data from Binance.
"""
import asyncio
from datetime import date, datetime, timedelta
from collections import defaultdict
from services.binance_service import BinanceService
from storage.store import DataStore
from utils.symbols import normalize_symbol
from utils.logger import get_logger
from models.schemas import DailyPrice


class PriceAgent:
    """Agent for fetching and processing Bitcoin price data."""

    def __init__(
        self,
        service: BinanceService | None = None,
        store: DataStore | None = None,
    ):
        self.service = service or BinanceService()
        self.store = store or DataStore()
        self._logger = get_logger("agents.price")

    async def fetch_and_process(
        self,
        days: int = 7,
        symbol: str = "BTCUSDT",
        end_date: date | None = None,
    ) -> list[DailyPrice]:
        """
        Fetch hourly data from Binance and aggregate to daily.

        Uses official python-binance library.
        Kline response format:
        [open_time, open, high, low, close, volume, close_time,
         quote_volume, trades, taker_buy_base, taker_buy_quote, ignore]

        Args:
            days: Number of days to fetch (default: 7)

        Returns:
            List of DailyPrice objects
        """
        end_date = end_date or date.today()
        start_date = end_date - timedelta(days=days - 1)

        # Fetch using official library
        normalized_symbol = normalize_symbol(symbol)
        cached = await self.store.fetch_prices(normalized_symbol, start_date, end_date)
        if len(cached) == days:
            self._logger.info(
                "cache_hit prices symbol=%s start=%s end=%s count=%d",
                normalized_symbol,
                start_date,
                end_date,
                len(cached),
            )
            return cached
        self._logger.info(
            "cache_miss prices symbol=%s start=%s end=%s cached=%d",
            normalized_symbol,
            start_date,
            end_date,
            len(cached),
        )

        print(f"  Fetching {days * 24} hourly candles...")
        self._logger.info(
            "binance_call klines symbol=%s interval=1h start=%s end=%s",
            normalized_symbol,
            start_date,
            end_date,
        )
        raw_klines = await asyncio.to_thread(
            self.service.get_historical_klines,
            symbol=normalized_symbol,
            interval="1h",
            start_str=start_date.isoformat(),
            end_str=(end_date + timedelta(days=1)).isoformat(),
        )

        print(f"  Got {len(raw_klines)} candles")

        daily_prices = self._aggregate_klines(raw_klines, start_date, end_date)
        await self.store.upsert_prices(normalized_symbol, daily_prices)
        return await self.store.fetch_prices(normalized_symbol, start_date, end_date)

    @staticmethod
    def _aggregate_klines(raw_klines: list, start_date: date, end_date: date) -> list[DailyPrice]:
        # Group by day
        daily_groups = defaultdict(list)
        for k in raw_klines:
            # k[0] = open_time in milliseconds
            dt = datetime.fromtimestamp(k[0] / 1000).date()
            if start_date <= dt <= end_date:
                daily_groups[dt].append(k)

        # Aggregate to daily
        daily_prices = []
        for day, candles in sorted(daily_groups.items()):
            opens = [float(c[1]) for c in candles]
            highs = [float(c[2]) for c in candles]
            lows = [float(c[3]) for c in candles]
            closes = [float(c[4]) for c in candles]
            volumes = [float(c[5]) for c in candles]
            buy_vols = [float(c[9]) for c in candles]  # taker_buy_base_volume

            total_volume = sum(volumes)
            total_buy_volume = sum(buy_vols)

            daily = DailyPrice(
                date=day,
                open=opens[0],
                high=max(highs),
                low=min(lows),
                close=closes[-1],
                volume=total_volume,
                buy_volume=total_buy_volume,
                sell_volume=total_volume - total_buy_volume,
                price_change_pct=((closes[-1] - opens[0]) / opens[0]) * 100 if opens[0] > 0 else 0,
                volatility=((max(highs) - min(lows)) / opens[0]) * 100 if opens[0] > 0 else 0,
                buy_sell_ratio=total_buy_volume / total_volume if total_volume > 0 else 0.5
            )
            daily_prices.append(daily)

        return daily_prices
