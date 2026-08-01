"""Datastore facade built on top of SQLAlchemy UoW."""
from __future__ import annotations

from datetime import date
from typing import Iterable

from sqlalchemy.ext.asyncio import AsyncEngine

from core.domain.calibration_record import CalibrationRunRecord
from core.domain.entities import DailyNewspaper, DailyPrice, DailySentiment, NewsItem
from core.domain.repositories import IDataStore
from core.domain.simulation_record import SimulationRunRecord
from infra.db.base import Base
from infra.db.session import engine
from infra.db.uow import SqlAlchemyUnitOfWork
from utils.logger import get_logger


class DataStore(IDataStore):
    def __init__(self, uow_factory=SqlAlchemyUnitOfWork, db_engine: AsyncEngine = engine):
        self.uow_factory = uow_factory
        self.engine = db_engine
        self._initialized = False
        self._logger = get_logger("infra.db.store")

    async def initialize(self) -> None:
        async with self.engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        self._initialized = True
        self._logger.info("db_init backend=postgresql url=%s", self.engine.url)

    async def _ensure_initialized(self) -> None:
        if not self._initialized:
            await self.initialize()

    async def fetch_prices(
        self,
        symbol: str,
        start_date: date,
        end_date: date,
    ) -> list[DailyPrice]:
        await self._ensure_initialized()
        async with self.uow_factory() as uow:
            assert uow.prices is not None
            rows = await uow.prices.fetch_range(symbol, start_date, end_date)
        return rows

    async def upsert_prices(self, symbol: str, prices: Iterable[DailyPrice]) -> None:
        await self._ensure_initialized()
        items = list(prices)
        async with self.uow_factory() as uow:
            assert uow.prices is not None
            await uow.prices.upsert_many(symbol, items)

    async def fetch_news(
        self,
        symbol: str,
        start_date: date,
        end_date: date,
    ) -> list[NewsItem]:
        await self._ensure_initialized()
        async with self.uow_factory() as uow:
            assert uow.news is not None
            rows = await uow.news.fetch_range(symbol, start_date, end_date)
        return rows

    async def upsert_news(self, symbol: str, items: Iterable[NewsItem]) -> None:
        await self._ensure_initialized()
        news_items = list(items)
        async with self.uow_factory() as uow:
            assert uow.news is not None
            await uow.news.upsert_many(symbol, news_items)

    async def fetch_sentiments(
        self,
        symbol: str,
        start_date: date,
        end_date: date,
    ) -> list[DailySentiment]:
        await self._ensure_initialized()
        async with self.uow_factory() as uow:
            assert uow.sentiments is not None
            rows = await uow.sentiments.fetch_range(symbol, start_date, end_date)
        return rows

    async def upsert_sentiments(
        self,
        symbol: str,
        sentiments: Iterable[DailySentiment],
    ) -> None:
        await self._ensure_initialized()
        items = list(sentiments)
        async with self.uow_factory() as uow:
            assert uow.sentiments is not None
            await uow.sentiments.upsert_many(symbol, items)

    async def upsert_newspapers(
        self,
        symbol: str,
        papers: Iterable[DailyNewspaper],
    ) -> None:
        await self._ensure_initialized()
        items = list(papers)
        async with self.uow_factory() as uow:
            assert uow.newspapers is not None
            await uow.newspapers.upsert_many(symbol, items)

    async def fetch_newspapers(
        self,
        symbol: str,
        start_date: date,
        end_date: date,
    ) -> list[DailyNewspaper]:
        await self._ensure_initialized()
        async with self.uow_factory() as uow:
            assert uow.newspapers is not None
            rows = await uow.newspapers.fetch_range(symbol, start_date, end_date)
        return rows

    async def upsert_simulations(
        self,
        records: Iterable[SimulationRunRecord],
    ) -> None:
        await self._ensure_initialized()
        items = list(records)
        async with self.uow_factory() as uow:
            assert uow.simulations is not None
            await uow.simulations.upsert_many(items)

    async def fetch_simulations(
        self,
        symbol: str,
        start_date: date,
        end_date: date,
    ) -> list[SimulationRunRecord]:
        await self._ensure_initialized()
        async with self.uow_factory() as uow:
            assert uow.simulations is not None
            rows = await uow.simulations.fetch_range(symbol, start_date, end_date)
        return rows

    async def fetch_all_simulations(self, symbol: str) -> list[SimulationRunRecord]:
        await self._ensure_initialized()
        async with self.uow_factory() as uow:
            assert uow.simulations is not None
            rows = await uow.simulations.fetch_all(symbol)
        return rows

    async def list_simulation_symbols(self) -> list[str]:
        await self._ensure_initialized()
        async with self.uow_factory() as uow:
            assert uow.simulations is not None
            symbols = await uow.simulations.list_symbols()
        return symbols

    async def fetch_all_prices(self, symbol: str) -> list[DailyPrice]:
        await self._ensure_initialized()
        async with self.uow_factory() as uow:
            assert uow.prices is not None
            rows = await uow.prices.fetch_all(symbol)
        return rows

    async def upsert_calibrations(
        self,
        records: Iterable[CalibrationRunRecord],
    ) -> None:
        await self._ensure_initialized()
        items = list(records)
        async with self.uow_factory() as uow:
            assert uow.calibrations is not None
            await uow.calibrations.upsert_many(items)

    async def fetch_calibrations(
        self,
        symbol: str,
        start_date: date,
        end_date: date,
    ) -> list[CalibrationRunRecord]:
        await self._ensure_initialized()
        async with self.uow_factory() as uow:
            assert uow.calibrations is not None
            rows = await uow.calibrations.fetch_range(symbol, start_date, end_date)
        return rows

    async def fetch_all_calibrations(self, symbol: str) -> list[CalibrationRunRecord]:
        await self._ensure_initialized()
        async with self.uow_factory() as uow:
            assert uow.calibrations is not None
            rows = await uow.calibrations.fetch_all(symbol)
        return rows

    async def fetch_latest_met_calibration(
        self,
        symbol: str,
    ) -> CalibrationRunRecord | None:
        await self._ensure_initialized()
        async with self.uow_factory() as uow:
            assert uow.calibrations is not None
            row = await uow.calibrations.fetch_latest_met(symbol)
        return row

    async def list_calibration_symbols(self) -> list[str]:
        await self._ensure_initialized()
        async with self.uow_factory() as uow:
            assert uow.calibrations is not None
            symbols = await uow.calibrations.list_symbols()
        return symbols

