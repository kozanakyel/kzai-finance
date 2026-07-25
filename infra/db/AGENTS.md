# Infra DB Guide

## Scope
All PostgreSQL persistence: ORM models, repositories, Unit of Work, the `DataStore` facade, session, and mappers.

## Rules
1. **Agents and chains use `DataStore`, not `SqlAlchemyUnitOfWork` directly.** `DataStore` lazily initializes the schema on first call.
2. **Never hold a UoW `async with` block open during an LLM call** — close it before any `await` on an LLM service.
3. **The three main tables (`prices`, `news`, `sentiments`) use a `(symbol, date)` composite PK**, so upserts (`ON CONFLICT DO UPDATE`) are safe to call repeatedly without duplication. Repositories must not switch to plain inserts. **This rule stops at those three tables — see rule 4.**
4. **`simulation_runs` is an APPEND-ONLY log and must never be keyed by `(symbol, simulation_date)`.** Its PK is a per-run `run_id` UUID and its `(symbol, simulation_date)` index is deliberately **non-unique**; the upsert conflict target is `run_id` alone. Deterministic pipeline data can safely be recomputed and overwritten — a simulation verdict cannot. LLM output is stochastic, so a composite key would let a re-run silently rewrite yesterday's published call, and a track record whose history can be rewritten is worth nothing. Multiple runs of one day are normal; the WS3 evaluator decides which one counts, never the database. `test_simulation_runs_is_an_append_only_log` and `test_two_runs_same_day_both_survive` exist to make this refactor fail loudly. Since plan 010 the table also holds the daily numeric-engine forecasts under their own `engine_version` (`engine-numeric-v1`) — the evaluator's engine segmentation keeps the two track records separate.
5. **`calibration_runs` (plan 010) carries the same append-only guarantee** — per-run UUID PK, non-unique `(symbol, calibration_date)` index, conflict target `run_id` alone. A MET/NOT-MET verdict history that can be rewritten proves nothing. θ is stored as `best_params` JSONB (an `EngineParams` dump — never 29 named columns; the chromosome contract lives in `ai/engine/parameters.py`); `run_dir` joins a row to its `outputs/calibration/<dir>` artifacts. Writes go through `ai/chains/calibration_persistence.py` (warn-and-return-None, never raise) — file artifacts stay primary. The alembic migration (`20260725_0004`) is the canonical schema record even though `DataStore.initialize()`'s `create_all` can also create the table.
6. **`VectorORM.metadata_field` maps to the column `"metadata"`** — the alias avoids clashing with SQLAlchemy's reserved `MetaData` attribute. Don't rename it.
7. **`settings.database_url` auto-prepends the `+asyncpg` driver** — pass a plain `postgresql://` connection string; the connection host lives in `.env`, not in code or docs.
8. **Never call `create_all` in production paths** other than `DataStore.initialize()`.
9. **Tests use `NullPool`** (via `session.py`) to prevent connection leaks against the pooled Supabase host. The database tier is opt-in: `pytest --run-db`.
