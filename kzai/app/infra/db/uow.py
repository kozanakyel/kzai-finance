"""Unit of Work backed by SQLAlchemy async sessions."""
from __future__ import annotations

from typing import Optional

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.infra.db.repositories import (
    AnchorRepository,
    AnchorStarknetRepository,
    CrowdRunRepository,
    NewspaperRepository,
    PersonaRepository,
    PriceRepository,
    SentimentRepository,
    SimulationRepository,
)
from app.infra.db.session import AsyncSessionLocal
from app.infra.db.unit_of_work import IUnitOfWork


class SqlAlchemyUnitOfWork(IUnitOfWork):
    def __init__(self, session_factory: async_sessionmaker[AsyncSession] = AsyncSessionLocal):
        self.session_factory = session_factory
        self.session: Optional[AsyncSession] = None
        self.prices: PriceRepository | None = None
        self.newspapers: NewspaperRepository | None = None
        self.sentiments: SentimentRepository | None = None
        self.simulations: SimulationRepository | None = None
        self.personas: PersonaRepository | None = None
        self.crowd_runs: CrowdRunRepository | None = None
        self.anchors: AnchorRepository | None = None
        self.anchor_starknet: AnchorStarknetRepository | None = None

    async def __aenter__(self) -> "SqlAlchemyUnitOfWork":
        self.session = self.session_factory()
        self.prices = PriceRepository(self.session)
        self.newspapers = NewspaperRepository(self.session)
        self.sentiments = SentimentRepository(self.session)
        self.simulations = SimulationRepository(self.session)
        self.personas = PersonaRepository(self.session)
        self.crowd_runs = CrowdRunRepository(self.session)
        self.anchors = AnchorRepository(self.session)
        self.anchor_starknet = AnchorStarknetRepository(self.session)
        return self

    async def __aexit__(self, exc_type, exc_value, traceback) -> None:
        if self.session is None:
            return
        if exc_type is None:
            await self.session.commit()
        else:
            await self.session.rollback()
        await self.session.close()
