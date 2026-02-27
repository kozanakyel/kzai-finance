"""Generic abstract repository for time-series domain entities."""
from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import date
from typing import Generic, TypeVar

T = TypeVar("T")


class AbstractRepository(ABC, Generic[T]):
    """Base repository contract for time-series domain entities.

    All concrete repositories work against a (symbol, date_range) key space.
    """

    @abstractmethod
    async def fetch_range(
        self,
        symbol: str,
        start_date: date,
        end_date: date,
    ) -> list[T]:
        """Return all entities for *symbol* between *start_date* and *end_date* inclusive."""
        raise NotImplementedError

    @abstractmethod
    async def upsert_many(self, symbol: str, entities: list[T]) -> None:
        """Persist *entities* for *symbol*, inserting or updating on conflict."""
        raise NotImplementedError
