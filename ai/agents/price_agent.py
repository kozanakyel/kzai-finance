"""Price agent responsible for fetching and aggregating market candles."""
from __future__ import annotations

from collections import defaultdict
from datetime import date, datetime, timedelta
from typing import Optional

from core.domain.entities import DailyPrice
from core.domain.repositories import IDataStore
from core.interfaces.financial_data_provider import IFinancialDataProvider, OHLCVBar
from infra.db.store import DataStore
from utils.logger import get_logger
from utils.symbols import normalize_symbol


class PriceAgent:
    def __init__(
        self,
        service: IFinancialDataProvider | None = None,
        store: IDataStore | None = None,
    ):
        if service is None:
            from infra.services.providers.factory import create_price_provider
            service = create_price_provider()
        self.service = service
        self.store = store or DataStore()
        self._logger = get_logger("ai.agents.price")

    async def fetch_and_process(
        self,
        days: int = 7,
        symbol: str = "BTCUSDT",
        end_date: date | None = None,
    ) -> list[DailyPrice]:
        end_date = end_date or date.today()
        start_date = end_date - timedelta(days=days - 1)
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

        start_dt = datetime(start_date.year, start_date.month, start_date.day)
        end_dt = datetime(
            (end_date + timedelta(days=1)).year,
            (end_date + timedelta(days=1)).month,
            (end_date + timedelta(days=1)).day,
        )

        ohlcv_bars = await self.service.get_ohlcv(
            symbol=normalized_symbol,
            interval="1h",
            start=start_dt,
            end=end_dt,
        )
        daily_prices = self._aggregate_ohlcv_bars(ohlcv_bars, start_date, end_date)
        await self.store.upsert_prices(normalized_symbol, daily_prices)
        return await self.store.fetch_prices(normalized_symbol, start_date, end_date)

    @staticmethod
    def _aggregate_ohlcv_bars(
        bars: list[OHLCVBar],
        start_date: date,
        end_date: date,
    ) -> list[DailyPrice]:
        """Aggregate hourly OHLCVBar list into daily DailyPrice objects."""
        daily_groups: dict[date, list[OHLCVBar]] = defaultdict(list)
        for bar in bars:
            bar_date = bar.timestamp.date()
            if start_date <= bar_date <= end_date:
                daily_groups[bar_date].append(bar)

        daily_prices: list[DailyPrice] = []
        for day, day_bars in sorted(daily_groups.items()):
            total_volume = sum(b.volume for b in day_bars)
            has_buy_sell = any(b.buy_volume is not None for b in day_bars)
            total_buy_volume = sum(b.buy_volume or 0.0 for b in day_bars) if has_buy_sell else 0.0
            total_sell_volume = total_volume - total_buy_volume

            opening_price = day_bars[0].open
            closing_price = day_bars[-1].close
            high = max(b.high for b in day_bars)
            low = min(b.low for b in day_bars)

            daily_prices.append(
                DailyPrice(
                    date=day,
                    open=opening_price,
                    high=high,
                    low=low,
                    close=closing_price,
                    volume=total_volume,
                    buy_volume=total_buy_volume,
                    sell_volume=total_sell_volume,
                    price_change_pct=(
                        ((closing_price - opening_price) / opening_price) * 100
                        if opening_price > 0
                        else 0.0
                    ),
                    volatility=(
                        ((high - low) / opening_price) * 100
                        if opening_price > 0
                        else 0.0
                    ),
                    # neutral 1.0 when provider does not supply buy/sell split
                    buy_sell_ratio=(
                        (total_buy_volume / total_volume if total_volume > 0 else 0.5)
                        if has_buy_sell
                        else 1.0
                    ),
                )
            )

        return daily_prices

    # ── Backward-compat alias ────────────────────────────────────────────────

    @staticmethod
    def _aggregate_klines(
        raw_klines: list,
        start_date: date,
        end_date: date,
    ) -> list[DailyPrice]:
        """Legacy helper kept for any direct callers outside the agent."""
        from infra.services.providers.binance_provider import BinanceDataProvider

        provider = BinanceDataProvider.__new__(BinanceDataProvider)
        bars = [provider._to_ohlcv_bar(k) for k in raw_klines]
        return PriceAgent._aggregate_ohlcv_bars(bars, start_date, end_date)
