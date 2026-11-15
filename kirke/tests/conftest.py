"""Tests run on real data: the real KZAI API, the real public market APIs and a real Postgres.

The database is ``kirke_test`` in the same local Postgres as development (created and migrated
here on first use), so tests never touch the desk's own rows. Report files go to
``storage/test``. Tests that call a paid model API are marked ``paid`` and run with ``--paid``.
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import asyncpg
import pytest
import pytest_asyncio
from sqlalchemy import text

from desk.config.settings import REPO_ROOT, settings
from desk.infra import http, tracing
from desk.infra.db import session as db_session

TEST_DB = "kirke_test"


def _test_url() -> str:
    return settings.kirke_database_url.rsplit("/", 1)[0] + f"/{TEST_DB}"


def pytest_addoption(parser):
    parser.addoption("--paid", action="store_true", default=False, help="also run tests that call paid model APIs")


def pytest_collection_modifyitems(config, items):
    if config.getoption("--paid"):
        return
    skip = pytest.mark.skip(reason="calls a paid model API; run with --paid")
    for item in items:
        if "paid" in item.keywords:
            item.add_marker(skip)


@pytest_asyncio.fixture(scope="session", autouse=True)
async def desk_database():
    """Create and migrate ``kirke_test``, point the desk at it, and start from empty tables.
    ``kzai_days`` is kept between runs: a stored day never changes."""
    admin = await asyncpg.connect(settings.kirke_database_url.rsplit("/", 1)[0] + "/postgres")
    try:
        if not await admin.fetchval("SELECT 1 FROM pg_database WHERE datname = $1", TEST_DB):
            await admin.execute(f'CREATE DATABASE "{TEST_DB}"')
    finally:
        await admin.close()
    subprocess.run([sys.executable, "-m", "alembic", "-x", f"url={_test_url()}", "upgrade", "head"],
                   cwd=REPO_ROOT, check=True, capture_output=True)
    db_session.use_database(_test_url().replace("postgresql://", "postgresql+asyncpg://", 1), pool=False)
    settings.storage_dir = REPO_ROOT / "storage" / "test"
    async with db_session.session() as db:
        await db.execute(text("TRUNCATE claims, evidence, reports, requests, subscribers RESTART IDENTITY CASCADE"))
    yield
    await db_session.dispose()
    await http.close()


@pytest.fixture(autouse=True)
def no_tracing(request):
    """Only the paid end-to-end tests send traces."""
    if "paid" in request.keywords:
        yield
        return
    with tracing.tracing_disabled():
        yield


@pytest.fixture
def out_dir() -> Path:
    path = REPO_ROOT / "storage" / "test"
    path.mkdir(parents=True, exist_ok=True)
    return path
