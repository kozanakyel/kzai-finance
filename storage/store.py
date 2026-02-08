"""
Storage facade for SQLite access.
"""
from __future__ import annotations

from datetime import date
from typing import Iterable

from config.settings import settings
from models.schemas import DailyPrice, DailySentiment
from storage.schema import init_db
from storage.uow import SqliteUnitOfWork
from utils.logger import get_logger


class DataStore:
    """Thin facade around the SQLite unit of work."""

    def __init__(self, db_path: str | None = None):
        self.db_path = db_path or settings.database_path
        self._initialized = False
        self._logger = get_logger("storage")

    async def initialize(self) -> None:
        await init_db(self.db_path)
        self._initialized = True
        self._logger.info("db_init path=%s", self.db_path)

    async def _ensure_initialized(self) -> None:
        if not self._initialized:
            await self.initialize()

    async def fetch_prices(self, symbol: str, start_date: date, end_date: date) -> list[DailyPrice]:
        await self._ensure_initialized()
        async with SqliteUnitOfWork(self.db_path) as uow:
            rows = await uow.prices.fetch_range(symbol, start_date, end_date)
        self._logger.info(
            "db_fetch prices symbol=%s start=%s end=%s count=%d",
            symbol,
            start_date,
            end_date,
            len(rows),
        )
        return rows

    async def upsert_prices(self, symbol: str, prices: Iterable[DailyPrice]) -> None:
        await self._ensure_initialized()
        prices_list = list(prices)
        async with SqliteUnitOfWork(self.db_path) as uow:
            await uow.prices.upsert_many(symbol, prices_list)
        self._logger.info("db_upsert prices symbol=%s count=%d", symbol, len(prices_list))

    async def fetch_news(self, symbol: str, start_date: date, end_date: date) -> list[dict]:
        await self._ensure_initialized()
        async with SqliteUnitOfWork(self.db_path) as uow:
            rows = await uow.news.fetch_range(symbol, start_date, end_date)
        self._logger.info(
            "db_fetch news symbol=%s start=%s end=%s count=%d",
            symbol,
            start_date,
            end_date,
            len(rows),
        )
        return rows

    async def upsert_news(self, symbol: str, items: Iterable[dict]) -> None:
        await self._ensure_initialized()
        items_list = list(items)
        async with SqliteUnitOfWork(self.db_path) as uow:
            await uow.news.upsert_many(symbol, items_list)
        self._logger.info("db_upsert news symbol=%s count=%d", symbol, len(items_list))

    async def fetch_sentiments(self, symbol: str, start_date: date, end_date: date) -> list[DailySentiment]:
        await self._ensure_initialized()
        async with SqliteUnitOfWork(self.db_path) as uow:
            rows = await uow.sentiments.fetch_range(symbol, start_date, end_date)
        self._logger.info(
            "db_fetch sentiments symbol=%s start=%s end=%s count=%d",
            symbol,
            start_date,
            end_date,
            len(rows),
        )
        return rows

    async def upsert_sentiments(self, symbol: str, sentiments: Iterable[DailySentiment]) -> None:
        await self._ensure_initialized()
        sentiments_list = list(sentiments)
        async with SqliteUnitOfWork(self.db_path) as uow:
            await uow.sentiments.upsert_many(symbol, sentiments_list)
        self._logger.info(
            "db_upsert sentiments symbol=%s count=%d",
            symbol,
            len(sentiments_list),
        )
