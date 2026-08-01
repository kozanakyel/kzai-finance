"""Unit of Work backed by SQLAlchemy async sessions."""
from __future__ import annotations

from typing import Optional

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from core.domain.unit_of_work import IUnitOfWork
from infra.db.repositories import (
    CalibrationRepository,
    NewsRepository,
    NewspaperRepository,
    PriceRepository,
    SentimentRepository,
    SimulationRepository,
)
from infra.db.session import AsyncSessionLocal
from infra.db.vector_repository import VectorStoreRepository


class SqlAlchemyUnitOfWork(IUnitOfWork):
    def __init__(self, session_factory: async_sessionmaker[AsyncSession] = AsyncSessionLocal):
        self.session_factory = session_factory
        self.session: Optional[AsyncSession] = None
        self.prices: PriceRepository | None = None
        self.news: NewsRepository | None = None
        self.newspapers: NewspaperRepository | None = None
        self.sentiments: SentimentRepository | None = None
        self.simulations: SimulationRepository | None = None
        self.calibrations: CalibrationRepository | None = None
        self.vectors: VectorStoreRepository | None = None

    async def __aenter__(self) -> "SqlAlchemyUnitOfWork":
        self.session = self.session_factory()
        self.prices = PriceRepository(self.session)
        self.news = NewsRepository(self.session)
        self.newspapers = NewspaperRepository(self.session)
        self.sentiments = SentimentRepository(self.session)
        self.simulations = SimulationRepository(self.session)
        self.calibrations = CalibrationRepository(self.session)
        self.vectors = VectorStoreRepository(self.session)
        return self

    async def __aexit__(self, exc_type, exc_value, traceback) -> None:
        if self.session is None:
            return
        if exc_type is None:
            await self.session.commit()
        else:
            await self.session.rollback()
        await self.session.close()
