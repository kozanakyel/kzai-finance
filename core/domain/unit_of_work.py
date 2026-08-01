"""Unit of work abstraction for persistence transactions."""
from __future__ import annotations

from abc import ABC, abstractmethod

from core.domain.repositories import (
    ICalibrationRepository,
    INewsRepository,
    INewspaperRepository,
    IPriceRepository,
    ISentimentRepository,
    ISimulationRepository,
)


class IUnitOfWork(ABC):
    prices: IPriceRepository
    news: INewsRepository
    newspapers: INewspaperRepository
    sentiments: ISentimentRepository
    simulations: ISimulationRepository
    calibrations: ICalibrationRepository

    @abstractmethod
    async def __aenter__(self) -> "IUnitOfWork":
        raise NotImplementedError

    @abstractmethod
    async def __aexit__(self, exc_type, exc_value, traceback) -> None:
        raise NotImplementedError

