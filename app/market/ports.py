"""What the market layer needs from a store. Implemented in ``app/infra/db``."""
from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import date
from typing import Iterable

from app.market.models import DailyNewspaper, DailyPrice, DailySentiment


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

    @abstractmethod
    async def fetch_by_date(self, symbol: str, target_date: date) -> DailyPrice | None:
        raise NotImplementedError

    @abstractmethod
    async def fetch_latest(self, symbol: str) -> DailyPrice | None:
        raise NotImplementedError

    @abstractmethod
    async def fetch_all(self, symbol: str) -> list[DailyPrice]:
        raise NotImplementedError

    @abstractmethod
    async def delete_by_date(self, symbol: str, target_date: date) -> None:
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

    @abstractmethod
    async def fetch_by_date(self, symbol: str, target_date: date) -> DailySentiment | None:
        raise NotImplementedError

    @abstractmethod
    async def fetch_latest(self, symbol: str) -> DailySentiment | None:
        raise NotImplementedError

    @abstractmethod
    async def fetch_all(self, symbol: str) -> list[DailySentiment]:
        raise NotImplementedError

    @abstractmethod
    async def delete_by_date(self, symbol: str, target_date: date) -> None:
        raise NotImplementedError


class INewspaperRepository(ABC):
    """Daily multi-source newspaper — a per-day input table.

    Keyed by ``(symbol, date)``, upserted.
    Re-creating a day's paper overwrites it — this is input data, not the
    append-only verdict log.
    """

    @abstractmethod
    async def fetch_range(
        self,
        symbol: str,
        start_date: date,
        end_date: date,
    ) -> list[DailyNewspaper]:
        raise NotImplementedError

    @abstractmethod
    async def upsert_many(self, symbol: str, papers: Iterable[DailyNewspaper]) -> None:
        raise NotImplementedError

    @abstractmethod
    async def fetch_by_date(self, symbol: str, target_date: date) -> DailyNewspaper | None:
        raise NotImplementedError

    @abstractmethod
    async def fetch_latest(self, symbol: str) -> DailyNewspaper | None:
        raise NotImplementedError

    @abstractmethod
    async def fetch_all(self, symbol: str) -> list[DailyNewspaper]:
        raise NotImplementedError

    @abstractmethod
    async def delete_by_date(self, symbol: str, target_date: date) -> None:
        raise NotImplementedError


class IMarketStore(ABC):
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

    @abstractmethod
    async def upsert_newspapers(
        self,
        symbol: str,
        papers: Iterable[DailyNewspaper],
    ) -> None:
        raise NotImplementedError

    @abstractmethod
    async def fetch_newspapers(
        self,
        symbol: str,
        start_date: date,
        end_date: date,
        editions: bool = True,
    ) -> list[DailyNewspaper]:
        """Each day's paper for ``symbol``: the global edition merged with the coin's desk
        (``app/market/newspaper/sections.py``). ``editions=False``: the stored rows only."""
        raise NotImplementedError

    @abstractmethod
    async def fetch_all_prices(self, symbol: str) -> list[DailyPrice]:
        """Full price history — the evaluator labels realized direction from it."""
        raise NotImplementedError
