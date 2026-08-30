# Infra DB Guide

## Scope
All PostgreSQL persistence: ORM models, repositories, Unit of Work, the `DataStore` facade, session, and mappers.

## Rules
1. **Agents and chains use `DataStore`, not `SqlAlchemyUnitOfWork` directly.** `DataStore` lazily initializes the schema on first call.
2. **Never hold a UoW `async with` block open during an LLM call** — close it before any `await` on an LLM service.
3. **The per-day input tables (`prices`, `news`, `sentiments`, `daily_newspapers`) use a `(symbol, date)` composite PK**, so upserts (`ON CONFLICT DO UPDATE`) are safe to call repeatedly without duplication. Repositories must not switch to plain inserts. `daily_newspapers` (plan 014) belongs in this family on purpose: the newspaper is input data whose re-creation legitimately overwrites, unlike the verdict logs — its `digest` JSONB keeps per-theme nulls (a failed source stays `null`, never a placeholder), and `payload` stores the full raw `NewspaperResult` for audit and for re-distilling without re-searching. **This rule stops at these input tables — see rule 4.**
4. **`simulation_runs` is an APPEND-ONLY log and must never be keyed by `(symbol, simulation_date)`.** Its PK is a per-run `run_id` UUID and its `(symbol, simulation_date)` index is deliberately **non-unique**; the upsert conflict target is `run_id` alone. Deterministic pipeline data can safely be recomputed and overwritten — a simulation verdict cannot. LLM output is stochastic, so a composite key would let a re-run silently rewrite yesterday's published call, and a track record whose history can be rewritten is worth nothing. Multiple runs of one day are normal; the WS3 evaluator decides which one counts, never the database. `test_simulation_runs_is_an_append_only_log` and `test_two_runs_same_day_both_survive` exist to make this refactor fail loudly. The `engine_version` / `ml_prediction` / `ml_confidence` columns this table once carried were dropped in the 2026-08-15 reset along with the numeric engine and the XGBoost baseline, so there is no longer anything to segment: every row is a simulation run. Do not reintroduce a segmentation column without a second producer to justify it.
5. **`VectorORM.metadata_field` maps to the column `"metadata"`** — the alias avoids clashing with SQLAlchemy's reserved `MetaData` attribute. Don't rename it.
6. **`settings.database_url` auto-prepends the `+asyncpg` driver** — pass a plain `postgresql://` connection string; the connection host lives in `.env`, not in code or docs.
7. **Never call `create_all` in production paths** other than `DataStore.initialize()`.
8. **Tests use `NullPool`** (via `session.py`) to prevent connection leaks against the pooled Supabase host. The database tier is opt-in: `pytest --run-db`.
