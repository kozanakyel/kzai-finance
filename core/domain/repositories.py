"""Repository and datastore abstractions."""
from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import date
from typing import Iterable

from core.domain.entities import DailyPrice, DailySentiment, NewsItem


class IPriceRepository(ABC):
    @abstractmethod
    async def fetch_range(
        self,
        symbol: str,
        start_date: date,
        end_date: date,
    ) -> list[DailyPrice]:
        raise NotImplementedError

    @abstractmethod
    async def upsert_many(self, symbol: str, prices: Iterable[DailyPrice]) -> None:
        raise NotImplementedError


class INewsRepository(ABC):
    @abstractmethod
    async def fetch_range(
        self,
        symbol: str,
        start_date: date,
        end_date: date,
    ) -> list[NewsItem]:
        raise NotImplementedError

    @abstractmethod
    async def upsert_many(self, symbol: str, news_items: Iterable[NewsItem]) -> None:
        raise NotImplementedError


class ISentimentRepository(ABC):
    @abstractmethod
    async def fetch_range(
        self,
        symbol: str,
        start_date: date,
        end_date: date,
    ) -> list[DailySentiment]:
        raise NotImplementedError

    @abstractmethod
    async def upsert_many(
        self,
        symbol: str,
        sentiments: Iterable[DailySentiment],
    ) -> None:
        raise NotImplementedError


class IDataStore(ABC):
    @abstractmethod
    async def initialize(self) -> None:
        raise NotImplementedError

    @abstractmethod
    async def fetch_prices(
        self,
        symbol: str,
        start_date: date,
        end_date: date,
    ) -> list[DailyPrice]:
        raise NotImplementedError

    @abstractmethod
    async def upsert_prices(self, symbol: str, prices: Iterable[DailyPrice]) -> None:
        raise NotImplementedError

    @abstractmethod
    async def fetch_news(
        self,
        symbol: str,
        start_date: date,
        end_date: date,
    ) -> list[NewsItem]:
        raise NotImplementedError

    @abstractmethod
    async def upsert_news(self, symbol: str, items: Iterable[NewsItem]) -> None:
        raise NotImplementedError

    @abstractmethod
    async def fetch_sentiments(
        self,
        symbol: str,
        start_date: date,
        end_date: date,
    ) -> list[DailySentiment]:
        raise NotImplementedError

    @abstractmethod
    async def upsert_sentiments(
        self,
        symbol: str,
        sentiments: Iterable[DailySentiment],
    ) -> None:
        raise NotImplementedError

