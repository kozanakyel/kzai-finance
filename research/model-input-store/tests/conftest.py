"""The test database, with two roles that can read all of `kzai`: one through default privileges on
new tables, one as a member of pg_read_all_data."""
from __future__ import annotations

import asyncio
from pathlib import Path

import asyncpg
import pytest
from app.infra.services.tracing import tracing_disabled
from temp_postgres import binaries, temp_postgres

SCHEMA = (Path(__file__).parents[1] / "schema.sql").read_text()


@pytest.fixture(autouse=True)
def _no_langfuse():
    with tracing_disabled():
        yield


@pytest.fixture(scope="session")
def cluster():
    if binaries() is None:
        pytest.skip("no local Postgres")
    with temp_postgres() as address:
        yield address


async def _make_databases(cluster) -> None:
    conn = await asyncpg.connect(cluster("kzai", "postgres"))
    for sql in ("CREATE DATABASE kzai", "CREATE ROLE api_role LOGIN", "CREATE ROLE readonly_role LOGIN",
                "GRANT pg_read_all_data TO readonly_role"):
        await conn.execute(sql)
    await conn.close()
    conn = await asyncpg.connect(cluster("kzai", "kzai"))
    await conn.execute("ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT SELECT ON TABLES TO api_role")
    await conn.execute(SCHEMA)        # the option not chosen: the same tables inside `kzai`
    await conn.close()


@pytest.fixture(scope="session")
def _databases(cluster) -> None:
    asyncio.run(_make_databases(cluster))


@pytest.fixture
async def dsn(cluster, _databases):
    """An empty kzai_inputs database, made the way schema.sql says."""
    conn = await asyncpg.connect(cluster("kzai", "postgres"))
    await conn.execute("DROP DATABASE IF EXISTS kzai_inputs WITH (FORCE)")
    await conn.execute("CREATE DATABASE kzai_inputs")
    await conn.execute("REVOKE CONNECT, TEMPORARY ON DATABASE kzai_inputs FROM PUBLIC")
    await conn.close()
    conn = await asyncpg.connect(cluster("kzai", "kzai_inputs"))
    await conn.execute(SCHEMA)
    await conn.close()
    return cluster("kzai", "kzai_inputs")
