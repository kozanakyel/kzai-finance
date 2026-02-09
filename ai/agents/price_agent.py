"""Price agent responsible for fetching and aggregating market candles."""
from __future__ import annotations

import asyncio
from collections import defaultdict
from datetime import date, datetime, timedelta

from core.domain.entities import DailyPrice
from core.domain.repositories import IDataStore
from infra.db.store import DataStore
from infra.services.binance_service import BinanceService
from utils.logger import get_logger
from utils.symbols import normalize_symbol


class PriceAgent:
    def __init__(
        self,
        service: BinanceService | None = None,
        store: IDataStore | None = None,
    ):
        self.service = service or BinanceService()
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

        raw_klines = await asyncio.to_thread(
            self.service.get_historical_klines,
            symbol=normalized_symbol,
            interval="1h",
            start_str=start_date.isoformat(),
            end_str=(end_date + timedelta(days=1)).isoformat(),
        )
        daily_prices = self._aggregate_klines(raw_klines, start_date, end_date)
        await self.store.upsert_prices(normalized_symbol, daily_prices)
        return await self.store.fetch_prices(normalized_symbol, start_date, end_date)

    @staticmethod
    def _aggregate_klines(
        raw_klines: list,
        start_date: date,
        end_date: date,
    ) -> list[DailyPrice]:
        daily_groups: dict[date, list] = defaultdict(list)
        for kline in raw_klines:
            dt = datetime.fromtimestamp(kline[0] / 1000).date()
            if start_date <= dt <= end_date:
                daily_groups[dt].append(kline)

        daily_prices: list[DailyPrice] = []
        for day, candles in sorted(daily_groups.items()):
            opens = [float(c[1]) for c in candles]
            highs = [float(c[2]) for c in candles]
            lows = [float(c[3]) for c in candles]
            closes = [float(c[4]) for c in candles]
            volumes = [float(c[5]) for c in candles]
            buy_volumes = [float(c[9]) for c in candles]

            total_volume = sum(volumes)
            total_buy_volume = sum(buy_volumes)
            opening_price = opens[0]

            daily_prices.append(
                DailyPrice(
                    date=day,
                    open=opening_price,
                    high=max(highs),
                    low=min(lows),
                    close=closes[-1],
                    volume=total_volume,
                    buy_volume=total_buy_volume,
                    sell_volume=total_volume - total_buy_volume,
                    price_change_pct=(
                        ((closes[-1] - opening_price) / opening_price) * 100
                        if opening_price > 0
                        else 0
                    ),
                    volatility=(
                        ((max(highs) - min(lows)) / opening_price) * 100
                        if opening_price > 0
                        else 0
                    ),
                    buy_sell_ratio=(
                        total_buy_volume / total_volume if total_volume > 0 else 0.5
                    ),
                )
            )

        return daily_prices

