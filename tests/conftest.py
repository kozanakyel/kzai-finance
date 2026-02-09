from __future__ import annotations

from collections import defaultdict
from datetime import date
from typing import Iterable

import pytest

from core.domain.entities import DailyPrice, DailySentiment, NewsItem


class InMemoryDataStore:
    def __init__(self):
        self._prices: dict[str, dict[date, DailyPrice]] = defaultdict(dict)
        self._news: dict[str, dict[date, NewsItem]] = defaultdict(dict)
        self._sentiments: dict[str, dict[date, DailySentiment]] = defaultdict(dict)
        self._initialized = False

    async def initialize(self) -> None:
        self._initialized = True

    async def fetch_prices(self, symbol: str, start_date: date, end_date: date) -> list[DailyPrice]:
        return [
            item
            for dt, item in sorted(self._prices[symbol].items())
            if start_date <= dt <= end_date
        ]

    async def upsert_prices(self, symbol: str, prices: Iterable[DailyPrice]) -> None:
        for price in prices:
            self._prices[symbol][price.date] = price

    async def fetch_news(self, symbol: str, start_date: date, end_date: date) -> list[NewsItem]:
        return [
            item
            for dt, item in sorted(self._news[symbol].items())
            if start_date <= dt <= end_date
        ]

    async def upsert_news(self, symbol: str, items: Iterable[NewsItem]) -> None:
        for item in items:
            self._news[symbol][item.date] = item

    async def fetch_sentiments(
        self,
        symbol: str,
        start_date: date,
        end_date: date,
    ) -> list[DailySentiment]:
        return [
            item
            for dt, item in sorted(self._sentiments[symbol].items())
            if start_date <= dt <= end_date
        ]

    async def upsert_sentiments(
        self,
        symbol: str,
        sentiments: Iterable[DailySentiment],
    ) -> None:
        for item in sentiments:
            self._sentiments[symbol][item.date] = item


@pytest.fixture
def in_memory_store() -> InMemoryDataStore:
    return InMemoryDataStore()

