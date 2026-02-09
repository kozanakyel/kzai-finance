"""Unit of work abstraction for persistence transactions."""
from __future__ import annotations

from abc import ABC, abstractmethod

from core.domain.repositories import INewsRepository, IPriceRepository, ISentimentRepository


class IUnitOfWork(ABC):
    prices: IPriceRepository
    news: INewsRepository
    sentiments: ISentimentRepository

    @abstractmethod
    async def __aenter__(self) -> "IUnitOfWork":
        raise NotImplementedError

    @abstractmethod
    async def __aexit__(self, exc_type, exc_value, traceback) -> None:
        raise NotImplementedError

