"""Tests run on real data: the real KZAI API, the real public market APIs and a real Postgres.

The database is ``kirke_test`` in the same local Postgres as development (created and migrated
here on first use), so tests never touch Kirke's own rows. Files go to a memory store, never to a
folder. Tests that call a paid model API are marked ``paid`` and run with ``--paid``; only they
send traces to Langfuse.
"""
from __future__ import annotations

import subprocess
import sys
from datetime import timedelta

import asyncpg
import pytest
import pytest_asyncio
from pydantic_ai import RunContext
from pydantic_ai.models.test import TestModel
from pydantic_ai.usage import RunUsage
from sqlalchemy import text

from app.config.settings import REPO_ROOT, settings
from app.evidence.log import EvidenceLog
from app.infra import http, tracing
from app.infra.db import session as db_session
from app.infra.db.models import Run
from app.infra.storage.base import new_secret
from app.infra.storage.memory import MemoryStore
from app.runtime.state import RunState, current_run
from app.shared.clock import today

TEST_DB = "kirke_test"


def _test_url() -> str:
    return settings.kirke_database_url.rsplit("/", 1)[0] + f"/{TEST_DB}"


def pytest_addoption(parser):
    parser.addoption("--paid", action="store_true", default=False, help="also run tests that call paid APIs (models, paid data)")


def pytest_collection_modifyitems(config, items):
    if config.getoption("--paid"):
        return
    skip = pytest.mark.skip(reason="calls a paid API; run with --paid")
    for item in items:
        if "paid" in item.keywords:
            item.add_marker(skip)


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    """A free source that has used up its daily allowance for this IP (bitcoin-data.com allows 15 calls
    a day) is not a fault of the code: such a test is reported as skipped, with the reason."""
    outcome = yield
    report = outcome.get_result()
    if report.when == "call" and report.failed and "free tier allows" in str(report.longrepr):
        report.outcome = "skipped"
        report.longrepr = (str(item.fspath), item.location[1] or 0, "Skipped: a free source's daily allowance is used up")


@pytest_asyncio.fixture(scope="session", autouse=True)
async def kirke_database():
    """Create and migrate ``kirke_test``, point Kirke at it, and start from empty tables.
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
    async with db_session.session() as db:
        await db.execute(text("TRUNCATE memories, conversation_messages, conversations, evidence, runs, source_cache, requests, subscribers, research_sources, research_notes, llm_counters, studio_members RESTART IDENTITY CASCADE"))
    settings.source_cache_enabled = False           # tests read the sources themselves; test_cache turns it on
    yield
    await db_session.dispose()
    await http.close()


@pytest.fixture(autouse=True)
def no_tracing(request):
    """Only the paid tests send traces."""
    if "paid" in request.keywords:
        yield
        return
    with tracing.tracing_disabled():
        yield


@pytest_asyncio.fixture
async def run_state():
    """A run row in the test database and its working state: a memory store, the last seven days as
    the window. ``current_run`` is set while the test runs, as the run code sets it."""
    async with db_session.session() as db:
        row = Run(kind="answer", status="running", secret=new_secret(), prompt_version="test")
        db.add(row)
        await db.flush()
        run_id = row.id
    state = RunState(run_id=run_id, kind="answer", today=today(), window_start=today() - timedelta(days=6),
                     window_end=today(), log=EvidenceLog(run_id), store=MemoryStore())
    token = current_run.set(state)
    try:
        yield state
    finally:
        current_run.reset(token)


@pytest.fixture
def ctx(run_state) -> RunContext[RunState]:
    """The context a tool receives, for calling tools directly without a model."""
    return RunContext(deps=run_state, model=TestModel(), usage=RunUsage())


@pytest.fixture(autouse=True)
def _no_auto_memory(monkeypatch):
    """Studio's automatic memory step calls a real model after every turn; tests that want it turn it on."""
    monkeypatch.setattr(settings, "studio_auto_memory", False)
