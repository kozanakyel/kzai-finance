"""Real-DB integration tests for VectorStoreRepository.

Each test uses a fresh NullPool engine to avoid asyncpg event-loop reuse issues
between tests. Records are isolated by a unique run_id in metadata and cleaned
up in a finally block.
"""
from __future__ import annotations

import uuid
from typing import AsyncGenerator, List

import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from core.config.settings import settings
from core.domain.vector_record import VectorRecord
from core.interfaces.vector_repository import IVectorRepository
from infra.db.vector_repository import VectorStoreRepository
from infra.services.vector_db_service import VectorDBService


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

DIMS = 1536


def _make_embedding(seed: float = 1.0) -> List[float]:
    """Return a normalised 1536-dim embedding seeded by a scalar."""
    raw = [seed] + [0.0] * (DIMS - 1)
    norm = sum(x * x for x in raw) ** 0.5
    return [x / norm for x in raw]


def _record(content: str, meta: dict, seed: float = 1.0) -> VectorRecord:
    return VectorRecord(content=content, embedding=_make_embedding(seed), metadata_field=meta)


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def run_id() -> str:
    """Unique ID per test run for metadata isolation."""
    return uuid.uuid4().hex[:10]


@pytest_asyncio.fixture
async def db_session() -> AsyncGenerator[AsyncSession, None]:
    """Fresh NullPool engine + session per test — no cross-test pool sharing."""
    engine = create_async_engine(settings.database_url, poolclass=NullPool)
    factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    async with factory() as session:
        yield session
    await engine.dispose()


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_upsert_and_fetch_all(db_session: AsyncSession, run_id: str) -> None:
    tag_a = f"tag_a_{run_id}"
    tag_b = f"tag_b_{run_id}"
    rec_a = _record("doc A", {"tag": tag_a}, seed=1.0)
    rec_b = _record("doc B", {"tag": tag_b}, seed=2.0)
    repo = VectorStoreRepository(db_session)

    try:
        ids = await repo.upsert([rec_a, rec_b])
        await db_session.commit()

        assert set(ids) == {rec_a.id, rec_b.id}

        results = await repo.fetch_all(metadata_filter={"tag": tag_a})
        assert len(results) == 1
        assert results[0].content == "doc A"
    finally:
        await repo.delete([rec_a.id, rec_b.id])
        await db_session.commit()


@pytest.mark.asyncio
async def test_search_cosine_nearest(db_session: AsyncSession, run_id: str) -> None:
    embedding = _make_embedding(seed=1.0)
    rec = _record("nearest doc", {"run": run_id}, seed=1.0)
    repo = VectorStoreRepository(db_session)

    try:
        await repo.upsert([rec])
        await db_session.commit()

        results = await repo.query(
            query_embedding=embedding,
            top_k=5,
            metadata_filter={"run": run_id},
        )
        assert len(results) >= 1
        assert results[0].id == rec.id
        assert results[0].distance < 0.01
    finally:
        await repo.delete([rec.id])
        await db_session.commit()


@pytest.mark.asyncio
async def test_query_metadata_filter(db_session: AsyncSession, run_id: str) -> None:
    tag_x = f"x_{run_id}"
    tag_y = f"y_{run_id}"
    rec_x = _record("doc x", {"run": run_id, "tag": tag_x}, seed=1.0)
    rec_y = _record("doc y", {"run": run_id, "tag": tag_y}, seed=1.0)
    repo = VectorStoreRepository(db_session)

    try:
        await repo.upsert([rec_x, rec_y])
        await db_session.commit()

        results = await repo.query(
            query_embedding=_make_embedding(1.0),
            top_k=10,
            metadata_filter={"tag": tag_x},
        )
        ids = [r.id for r in results]
        assert rec_x.id in ids
        assert rec_y.id not in ids
    finally:
        await repo.delete([rec_x.id, rec_y.id])
        await db_session.commit()


@pytest.mark.asyncio
async def test_query_metadata_exclude_filter(db_session: AsyncSession, run_id: str) -> None:
    tag_keep = f"keep_{run_id}"
    tag_drop = f"drop_{run_id}"
    rec_keep = _record("keep me", {"run": run_id, "label": tag_keep}, seed=1.0)
    rec_drop = _record("drop me", {"run": run_id, "label": tag_drop}, seed=1.0)
    repo = VectorStoreRepository(db_session)

    try:
        await repo.upsert([rec_keep, rec_drop])
        await db_session.commit()

        results = await repo.query(
            query_embedding=_make_embedding(1.0),
            top_k=10,
            metadata_filter={"run": run_id},
            metadata_exclude_filter={"label": [tag_drop]},
        )
        ids = [r.id for r in results]
        assert rec_keep.id in ids
        assert rec_drop.id not in ids
    finally:
        await repo.delete([rec_keep.id, rec_drop.id])
        await db_session.commit()


@pytest.mark.asyncio
async def test_query_metadata_include_filter(db_session: AsyncSession, run_id: str) -> None:
    tag_inc = f"inc_{run_id}"
    tag_oth = f"oth_{run_id}"
    rec_inc = _record("include me", {"run": run_id, "label": tag_inc}, seed=1.0)
    rec_oth = _record("other", {"run": run_id, "label": tag_oth}, seed=1.0)
    repo = VectorStoreRepository(db_session)

    try:
        await repo.upsert([rec_inc, rec_oth])
        await db_session.commit()

        results = await repo.query(
            query_embedding=_make_embedding(1.0),
            top_k=10,
            metadata_filter={"run": run_id},
            metadata_include_filter={"label": [tag_inc]},
        )
        ids = [r.id for r in results]
        assert rec_inc.id in ids
        assert rec_oth.id not in ids
    finally:
        await repo.delete([rec_inc.id, rec_oth.id])
        await db_session.commit()


@pytest.mark.asyncio
async def test_query_include_vector(db_session: AsyncSession, run_id: str) -> None:
    embedding = _make_embedding(seed=1.0)
    rec = _record("vector included", {"run": run_id}, seed=1.0)
    repo = VectorStoreRepository(db_session)

    try:
        await repo.upsert([rec])
        await db_session.commit()

        results = await repo.query(
            query_embedding=embedding,
            top_k=5,
            metadata_filter={"run": run_id},
            is_include_vector=True,
        )
        assert len(results) >= 1
        assert isinstance(results[0].embedding, list)
        assert len(results[0].embedding) == DIMS
    finally:
        await repo.delete([rec.id])
        await db_session.commit()


@pytest.mark.asyncio
async def test_delete(db_session: AsyncSession, run_id: str) -> None:
    rec = _record("to be deleted", {"run": run_id}, seed=1.0)
    repo = VectorStoreRepository(db_session)

    await repo.upsert([rec])
    await db_session.commit()

    await repo.delete([rec.id])
    await db_session.commit()

    results = await repo.fetch_all(metadata_filter={"run": run_id})
    assert results == []


@pytest.mark.asyncio
async def test_vector_db_service_wraps_repository(db_session: AsyncSession, run_id: str) -> None:
    """VectorDBService delegates correctly to IVectorRepository."""
    repo = VectorStoreRepository(db_session)
    assert isinstance(repo, IVectorRepository)

    svc = VectorDBService(repository=repo)
    rec = _record("service test doc", {"run": run_id}, seed=1.0)

    try:
        ids = await svc.upsert([rec])
        await db_session.commit()
        assert rec.id in ids

        results = await svc.fetch_all(metadata_filter={"run": run_id})
        assert len(results) == 1
        assert results[0].content == "service test doc"

        query_results = await svc.search(
            embedding=_make_embedding(seed=1.0),
            top_k=5,
            metadata_filter={"run": run_id},
        )
        assert len(query_results) >= 1
        assert query_results[0].id == rec.id
    finally:
        await svc.delete([rec.id])
        await db_session.commit()
