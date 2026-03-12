# Infra DB Guide

## Scope
All PostgreSQL persistence: ORM models, repositories, Unit of Work, DataStore facade, session, mappers.

## Files
- `models.py` — ORM: `PriceORM`, `NewsORM`, `SentimentORM` (composite PK: symbol+date), `VectorORM` (UUID, 1536-dim pgvector)
- `repositories.py` — `PriceRepository`, `NewsRepository`, `SentimentRepository`; implement `core/domain/repositories.py` interfaces; all writes use `ON CONFLICT DO UPDATE`
- `vector_repository.py` — `VectorStoreRepository`; pgvector cosine similarity search
- `uow.py` — `SqlAlchemyUnitOfWork`; async context manager; commits on clean exit, rolls back on exception; exposes `.prices`, `.news`, `.sentiments`, `.vectors`
- `store.py` — `DataStore(IDataStore)`; facade over UoW; lazy-initializes schema on first call via `_ensure_initialized()`; **this is what agents and chains use**
- `session.py` — `AsyncSessionLocal`, `engine`; NullPool used in tests to prevent connection leaks
- `base.py` — `DeclarativeBase`
- `mappers/` — `price_mapper.py`, `news_mapper.py`, `sentiment_mapper.py`; pure functions `orm_to_domain()` + `domain_to_orm_dict()`

## Rules
1. Agents and chains use `DataStore`, not `SqlAlchemyUnitOfWork` directly.
2. Never hold a UoW `async with` block open during an LLM call — close it before any `await` on an LLM service.
3. All three main tables use `(symbol, date)` composite PK — upserts are safe to call repeatedly without duplication.
4. `VectorORM.metadata_field` maps to column `"metadata"` (alias avoids clash with SQLAlchemy's `MetaData` attribute).
5. Connection string: `postgresql://postgres.gumcnueyyxpmruwymehz:[pw]@aws-1-eu-central-1.pooler.supabase.com:5432/postgres` — `settings.database_url` auto-prepends `+asyncpg` driver.
6. Never run schema migrations by calling `create_all` in production code paths other than `DataStore.initialize()`.
