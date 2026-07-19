# Infra DB Guide

## Scope
All PostgreSQL persistence: ORM models, repositories, Unit of Work, the `DataStore` facade, session, and mappers.

## Rules
1. **Agents and chains use `DataStore`, not `SqlAlchemyUnitOfWork` directly.** `DataStore` lazily initializes the schema on first call.
2. **Never hold a UoW `async with` block open during an LLM call** — close it before any `await` on an LLM service.
3. **The three main tables use a `(symbol, date)` composite PK**, so upserts (`ON CONFLICT DO UPDATE`) are safe to call repeatedly without duplication. Repositories must not switch to plain inserts.
4. **`VectorORM.metadata_field` maps to the column `"metadata"`** — the alias avoids clashing with SQLAlchemy's reserved `MetaData` attribute. Don't rename it.
5. **`settings.database_url` auto-prepends the `+asyncpg` driver** — pass a plain `postgresql://` connection string; the connection host lives in `.env`, not in code or docs.
6. **Never call `create_all` in production paths** other than `DataStore.initialize()`.
7. **Tests use `NullPool`** (via `session.py`) to prevent connection leaks against the pooled Supabase host.
