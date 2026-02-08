"""
Price Agent - Fetches and processes Bitcoin price data from Binance.
"""
from datetime import datetime
from collections import defaultdict
from services.binance_service import BinanceService
from utils.symbols import normalize_symbol
from models.schemas import DailyPrice


class PriceAgent:
    """Agent for fetching and processing Bitcoin price data."""

    def __init__(self):
        self.service = BinanceService()

    def fetch_and_process(self, days: int = 7, symbol: str = "BTCUSDT") -> list[DailyPrice]:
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
        print(f"  Fetching {days * 24} hourly candles...")

        # Fetch using official library
        normalized_symbol = normalize_symbol(symbol)
        raw_klines = self.service.get_klines(
            symbol=normalized_symbol,
            interval="1h",
            limit=days * 24
        )

        print(f"  Got {len(raw_klines)} candles")

        # Group by day
        daily_groups = defaultdict(list)
        for k in raw_klines:
            # k[0] = open_time in milliseconds
            dt = datetime.fromtimestamp(k[0] / 1000)
            daily_groups[dt.date()].append(k)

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
