"""
Unit of Work for SQLite operations.
"""
from __future__ import annotations

import aiosqlite

from storage.repositories import PriceRepository, NewsRepository, SentimentRepository


class SqliteUnitOfWork:
    """Async unit of work wrapping a single SQLite transaction."""

    def __init__(self, db_path: str):
        self._db_path = db_path
        self._conn: aiosqlite.Connection | None = None
        self.prices: PriceRepository | None = None
        self.news: NewsRepository | None = None
        self.sentiments: SentimentRepository | None = None

    async def __aenter__(self) -> "SqliteUnitOfWork":
        self._conn = await aiosqlite.connect(self._db_path)
        self._conn.row_factory = aiosqlite.Row
        await self._conn.execute("PRAGMA foreign_keys = ON;")
        self.prices = PriceRepository(self._conn)
        self.news = NewsRepository(self._conn)
        self.sentiments = SentimentRepository(self._conn)
        return self

    async def __aexit__(self, exc_type, exc, tb) -> None:
        if self._conn is None:
            return
        if exc_type:
            await self._conn.rollback()
        else:
            await self._conn.commit()
        await self._conn.close()
