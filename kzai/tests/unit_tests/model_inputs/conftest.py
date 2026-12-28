"""The test database, with two roles that can read all of `kzai`: one through default privileges on
new tables, one as a member of pg_read_all_data."""
from __future__ import annotations

import asyncio

import asyncpg
import pytest

from app.infra.model_inputs.store import SCHEMA, create_database
from tests.unit_tests.model_inputs.temp_postgres import binaries, temp_postgres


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
    await conn.execute(SCHEMA.read_text())        # the option not chosen: the same tables inside `kzai`
    await conn.close()


@pytest.fixture(scope="session")
def _databases(cluster) -> None:
    asyncio.run(_make_databases(cluster))


@pytest.fixture
async def address(cluster, _databases) -> str:
    """An empty inputs database, made the way the server's is."""
    conn = await asyncpg.connect(cluster("kzai", "postgres"))
    await conn.execute("DROP DATABASE IF EXISTS kzai_inputs WITH (FORCE)")
    await conn.close()
    await create_database(cluster("kzai", "kzai_inputs"))
    return cluster("kzai", "kzai_inputs")
