#!/bin/bash
# kzai-finance — SessionStart hook for Claude Code on the web.
#
# Cloud sessions cannot open raw TCP to Supabase (only HTTPS leaves the container), so
# tests (`pytest --run-db`) and `alembic upgrade head` run against a throw-away local
# PostgreSQL 16 + pgvector on port 5433. Production reads go through the Supabase MCP /
# Management API and production migrations through scripts/alembic_via_https.py.
# See AGENTS.md, Cloud Sessions.
#
# Idempotent. The environment setup script may already have installed pgvector and run
# initdb (that disk state is cached); this hook only has to start the server, which a
# cached container never keeps running.
set -uo pipefail

if [ "${CLAUDE_CODE_REMOTE:-}" != "true" ]; then
  exit 0
fi

PGBIN=/usr/lib/postgresql/16/bin
PGD=/var/lib/postgresql/kzai_local
PORT=5433
DB=kzai_test
LOCAL_URL="postgresql://postgres@127.0.0.1:${PORT}/${DB}"
PSQL="psql -q -h 127.0.0.1 -p ${PORT} -U postgres"

if [ ! -x "$PGBIN/postgres" ]; then
  echo "session-start: postgresql-16 server binaries missing; skipping local DB" >&2
  exit 0
fi

# pgvector: models.py needs the `vector` type (vector_databases.embedding).
if [ ! -f /usr/lib/postgresql/16/lib/vector.so ]; then
  apt-get install -y --no-install-recommends postgresql-16-pgvector >/dev/null 2>&1 \
    || echo "session-start: WARN pgvector install failed" >&2
fi

if [ ! -f "$PGD/PG_VERSION" ]; then
  mkdir -p "$PGD" && chown postgres:postgres "$PGD"
  su postgres -c "$PGBIN/initdb -D $PGD -U postgres --auth=trust" >/dev/null 2>&1 \
    || echo "session-start: WARN initdb failed" >&2
fi

if ! pg_isready -h 127.0.0.1 -p "$PORT" -q; then
  rm -f "$PGD/postmaster.pid"   # stale pid from a cached snapshot
  su postgres -c "$PGBIN/pg_ctl -D $PGD -o '-p $PORT -k /tmp' -l $PGD/log.txt start" >/dev/null 2>&1
  for _ in $(seq 1 15); do pg_isready -h 127.0.0.1 -p "$PORT" -q && break; sleep 1; done
fi

if ! pg_isready -h 127.0.0.1 -p "$PORT" -q; then
  echo "session-start: WARN local postgres did not start; see $PGD/log.txt" >&2
  exit 0
fi

$PSQL -tc "select 1 from pg_database where datname='${DB}'" | grep -q 1 \
  || $PSQL -c "create database ${DB}"
$PSQL -d "$DB" -c "create extension if not exists vector" >/dev/null 2>&1

# Point the app at the local DB for this session. Written last so a session without
# a working local DB keeps whatever the environment provides.
if [ -n "${CLAUDE_ENV_FILE:-}" ]; then
  echo "export SUPABASE_CONNECTION_STRING=\"${LOCAL_URL}\"" >> "$CLAUDE_ENV_FILE"
fi

cd "${CLAUDE_PROJECT_DIR:-/home/user/kzai-finance}" || exit 0
if ! out=$(SUPABASE_CONNECTION_STRING="$LOCAL_URL" alembic -q upgrade head 2>&1); then
  echo "session-start: WARN alembic upgrade head failed:" >&2
  echo "$out" | tail -5 >&2
fi

echo "session-start: local postgres ready on ${LOCAL_URL}"
exit 0
