"""A real store for the anchor tests whose writes never persist.

Every session of the store shares one connection inside one outer transaction, so a
commit is only a savepoint and the fixture's rollback takes everything back: the anchor
rows the tests write, the stored values they tamper with, and the removal of a chain the
database may already hold for the crowd. A lock keeps the store's parallel reads from
overlapping on that one connection.
"""
from __future__ import annotations

import asyncio
from datetime import date

import httpx
import pytest
import pytest_asyncio
from sqlalchemy import delete
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.api.main import create_app
from app.config.settings import settings
from app.crowd.config import DEFAULT_POPULATION_ID
from app.infra.db.models import AnchorORM
from app.infra.db.store import DataStore
from app.infra.db.uow import SqlAlchemyUnitOfWork

POP, SYM = DEFAULT_POPULATION_ID, settings.default_symbol
KEY = "anchor-test-key"
# Nothing listens here: a real refused connection, so a row is written without a proof.
NO_CALENDARS = ("http://127.0.0.1:9",)


@pytest_asyncio.fixture
async def anchor_store():
    engine = create_async_engine(settings.database_url, poolclass=NullPool)
    store = DataStore(db_engine=engine)
    try:
        await store.initialize()
        connection = await engine.connect()
    except Exception as exc:  # noqa: BLE001 - whatever keeps the database away skips the test
        pytest.skip(f"Database unavailable for the anchor tests: {exc}")
    outer = await connection.begin()
    factory = async_sessionmaker(bind=connection, class_=AsyncSession, expire_on_commit=False,
                                 join_transaction_mode="create_savepoint")
    lock = asyncio.Lock()

    class OneConnectionUnitOfWork(SqlAlchemyUnitOfWork):
        def __init__(self) -> None:
            super().__init__(factory)

        async def __aenter__(self):
            await lock.acquire()
            return await super().__aenter__()

        async def __aexit__(self, exc_type, exc_value, traceback) -> None:
            try:
                await super().__aexit__(exc_type, exc_value, traceback)
            finally:
                lock.release()

    store.uow_factory = OneConnectionUnitOfWork
    store.connection = connection            # for the tests that change a stored value
    # The tests start from an empty chain, whatever the database already holds.
    await connection.execute(delete(AnchorORM).where(AnchorORM.symbol == SYM, AnchorORM.population_id == POP))
    try:
        yield store
    finally:
        await outer.rollback()
        await connection.close()
        await engine.dispose()


@pytest_asyncio.fixture
async def stored_days(anchor_store) -> list[date]:
    """The stored days of the default crowd, oldest first. The tests need at least four."""
    runs = await anchor_store.fetch_crowd_runs(POP, SYM, date.min, date.max)
    days = sorted({r.simulation_date for r in runs})
    if len(days) < 4:
        pytest.skip(f"{SYM}/{POP} has {len(days)} stored day(s); the anchor tests need four")
    return days


@pytest_asyncio.fixture
async def api(anchor_store, monkeypatch):
    """The real app over the rolled-back store, called in the test's own event loop."""
    monkeypatch.setattr(settings, "kzai_api_key", KEY)
    monkeypatch.setattr(settings, "api_cache_seconds", 0)

    async def store_factory():
        return anchor_store

    app = create_app(store_factory)
    async with app.router.lifespan_context(app), httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://api", headers={"Authorization": f"Bearer {KEY}"}
    ) as client:
        yield client
