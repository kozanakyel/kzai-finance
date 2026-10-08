# Claude Code cloud sessions — session management

How the repo is developed from a Claude Code on the web container (kozanakyel's
`kzai-finance` environment). Read this before touching the database, running the db test
tier, or migrating from a cloud session. Verified 2026-09-25.

## The one constraint: HTTPS only

The container's egress is an HTTPS proxy. Raw TCP never leaves it, and the proxy
documentation lists "raw-TCP databases" as unsupported (not a policy allowlist issue — a
custom Supabase domain would not help, it only fronts the REST/Auth API).

| Path | From a cloud session |
|---|---|
| Supabase Postgres, ports 5432 / 6543 (asyncpg, `alembic upgrade head`, the daily pipeline) | **blocked** (TCP timeout) |
| Supabase Management API `api.supabase.com` (`SUPABASE_ACCESS_TOKEN`) | works — runs SQL over HTTPS |
| Supabase MCP server (`execute_sql`, `list_tables`, `apply_migration`, `query_logs`) | works |
| PostgREST `/rest/v1` (`SUPABASE_SERVICE_ROLE_KEY`) | works |
| OpenAI, Anthropic (key as `KZAI_ANTHROPIC_API_KEY`, verified 2026-10-08), Perplexity, Tavily, LangSmith, BrightData Web Unlocker, Resend, yfinance | work |
| Binance | geo-blocked from the container ("restricted location"); the tests that touch it fail here |
| xAI | 403, team credits exhausted; the newspaper agent has routed around it since 2026-09-17 |

## What runs where

1. **Development, `pytest --run-db`, alembic experiments → local PostgreSQL 16 + pgvector on
   port 5433**, started by `.claude/hooks/session-start.sh` at every session start. The hook
   creates `kzai_test`, enables `vector`, runs `alembic upgrade head` against it and exports
   `SUPABASE_CONNECTION_STRING=postgresql://postgres@127.0.0.1:5433/kzai_test` into the
   session. The environment variable of the same name in the cloud environment settings
   points at the same local URL, so both agree. The local DB has the schema and no data;
   the db-tier fixtures write their own rows.
2. **Reading production data → Supabase MCP or the Management API**, never asyncpg. The
   daily pipeline (`crowd`, `newspaper`, `scripts/daily_run.py`) stays on its cron host; it is
   not launched from a cloud session.
3. **Production migrations → `scripts/alembic_via_https.py`.** Alembic's offline mode renders
   `alembic upgrade <current>:head --sql` to plain SQL (with the `alembic_version` update and
   `BEGIN`/`COMMIT`), and the Management API executes it in one request = one transaction.
   Dry run by default, `--apply` to execute. Equivalent by hand: read
   `select version_num from alembic_version` through MCP, render the SQL, run it with MCP
   `execute_sql`. Running `alembic upgrade head` from a machine with TCP access updates the
   same `alembic_version` row, so the two paths mix freely — just not concurrently.
   Offline mode renders DDL only: a migration that reads data via `op.get_bind()` must run
   from a TCP-capable host (your machine or GitHub Actions). Try every migration on the local
   DB first.
4. **Data backfills that need asyncpg → `scripts/crowd_mirror_via_https.py`.** `pull` copies
   the crowd tables (`personas`, `daily_newspapers`, `crowd_runs`, `persona_days`) for one
   population from production into the local Postgres through the Management API, losslessly
   (json/jsonb travel as text, so rebuilt persona inputs hash-match `input_hash`); the backfill
   then runs locally; `push-audits --apply` upserts the resulting `crowd_run_audits` rows back,
   one request = one transaction. Production's append-only tables are only ever read. First
   used 2026-10-04 for the plan 019 stage 0 backfill: 20 runs, 719/719 decisions, checksums
   equal on both sides.

## Environment setup script vs. the hook

The environment's setup script runs once per ~7 days as root, possibly before the repo is
cloned, and its **disk** state is cached; a running postgres process is not. So the split is:

- **setup script** (in the cloud environment settings, not in the repo): pip requirements,
  `apt-get install postgresql-16-pgvector`, `initdb` into `/var/lib/postgresql/kzai_local`.
  Optional — the hook does all of it when missing — but it makes session start ~1 s instead
  of ~20 s.
- **`.claude/hooks/session-start.sh`** (in the repo, registered in `.claude/settings.json`):
  start the server, create the DB, migrate, export the URL. Idempotent, synchronous, only
  acts when `CLAUDE_CODE_REMOTE=true`, never fails the session (warnings go to stderr).

Check in a fresh session: `pg_isready -h 127.0.0.1 -p 5433` and
`python -c "from core.config.settings import settings; print(settings.database_url)"`.

## Known stale tests (2026-09-25)

`tests/unit_tests/db_tests/test_db_schema.py::test_schema_has_expected_tables`,
`test_calibration_runs_is_an_append_only_log` and `test_prices_table_columns` predate plan 015:
they expect the dropped `news` / `calibration_runs` ORM tables and do not know `personas`,
`crowd_runs`, `persona_days`. They fail against Supabase too and need updating, not the DB.
