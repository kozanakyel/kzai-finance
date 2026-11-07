"""Unit of work abstraction for persistence transactions."""
from __future__ import annotations

from abc import ABC, abstractmethod

from app.crowd.ports import ISimulationRepository
from app.market.ports import (
    INewspaperRepository,
    IPriceRepository,
    ISentimentRepository,
)


class IUnitOfWork(ABC):
    prices: IPriceRepository
    newspapers: INewspaperRepository
    sentiments: ISentimentRepository
    simulations: ISimulationRepository

    @abstractmethod
    async def __aenter__(self) -> "IUnitOfWork":
        raise NotImplementedError

    @abstractmethod
    async def __aexit__(self, exc_type, exc_value, traceback) -> None:
        raise NotImplementedError

