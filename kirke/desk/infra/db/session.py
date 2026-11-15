"""Async SQLAlchemy engine and session factory for Kirke's own Postgres."""
from __future__ import annotations

from contextlib import asynccontextmanager
from typing import AsyncIterator

from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from desk.config.settings import settings

_engine: AsyncEngine | None = None
_factory: async_sessionmaker[AsyncSession] | None = None


def use_database(url: str | None = None, *, pool: bool = True) -> AsyncEngine:
    """Point the desk at a database. The default is the one in settings; tests pass their own."""
    global _engine, _factory
    kwargs = {"pool_size": 5, "max_overflow": 5, "pool_pre_ping": True} if pool else {"poolclass": NullPool}
    _engine = create_async_engine(url or settings.database_url, echo=False, **kwargs)
    _factory = async_sessionmaker(bind=_engine, class_=AsyncSession, expire_on_commit=False)
    return _engine


def engine() -> AsyncEngine:
    return _engine or use_database()


@asynccontextmanager
async def session() -> AsyncIterator[AsyncSession]:
    """One unit of work: commits on success, rolls back on error."""
    engine()
    assert _factory is not None
    async with _factory() as db:
        try:
            yield db
            await db.commit()
        except BaseException:
            await db.rollback()
            raise


async def dispose() -> None:
    global _engine, _factory
    if _engine is not None:
        await _engine.dispose()
    _engine, _factory = None, None
