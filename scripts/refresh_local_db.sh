#!/usr/bin/env bash
# Refresh the local development database from the live record.
#
# The live database sits on the server and is not reachable from outside, so tests and
# local commands run against a copy in a local Docker container (kzai-local-pg). This
# script takes a fresh dump of the live database over ssh (read only) and replaces the
# local copy with it. Run it whenever the local copy is too old:
#
#     bash scripts/refresh_local_db.sh
#
# It reads DATABASE_URL and VPS_HOST from .env and refuses to run unless DATABASE_URL
# points at 127.0.0.1, so it can never drop anything but the local copy.
set -euo pipefail
cd "$(dirname "$0")/.."

# .env is written on Windows: strip carriage returns (octal 015) from everything read.
env_get() { grep -E "^$1=" .env | head -1 | cut -d= -f2- | tr -d '\015'; }

URL=$(env_get DATABASE_URL)
case "$URL" in
  *@127.0.0.1:*|*@localhost:*) ;;
  *) echo "DATABASE_URL in .env must point at 127.0.0.1; refusing to touch anything else"; exit 1 ;;
esac
PARTS=$(python -c "import sys, urllib.parse as u; p = u.urlparse(sys.argv[1]); print(p.username, p.password, p.port, p.path.lstrip('/'))" "$URL" | tr -d '\015')
read -r DB_USER DB_PASS DB_PORT DB_NAME <<< "$PARTS"

NAME=kzai-local-pg
if ! docker inspect "$NAME" >/dev/null 2>&1; then
  docker run -d --name "$NAME" -e POSTGRES_USER="$DB_USER" -e POSTGRES_PASSWORD="$DB_PASS" \
    -e POSTGRES_DB="$DB_NAME" -p "127.0.0.1:$DB_PORT:5432" pgvector/pgvector:0.8.7-pg17 >/dev/null
fi
docker start "$NAME" >/dev/null
until docker exec "$NAME" pg_isready -U "$DB_USER" -d postgres -q; do sleep 1; done

echo "dumping the live record (read only) ..."
ssh -i "$HOME/.ssh/kzai_deploy" -o IdentitiesOnly=yes -o BatchMode=yes "root@$(env_get VPS_HOST)" \
  'docker exec kzai-pg pg_dump -U kzai -Fc kzai' | docker exec -i "$NAME" sh -c 'cat > /tmp/kzai.dump'

echo "replacing the local copy ..."
docker exec "$NAME" psql -U "$DB_USER" -d postgres -X -q -v ON_ERROR_STOP=1 \
  -c "DROP DATABASE IF EXISTS $DB_NAME WITH (FORCE)" -c "CREATE DATABASE $DB_NAME OWNER $DB_USER"
docker exec "$NAME" psql -U "$DB_USER" -d "$DB_NAME" -X -q -c "CREATE EXTENSION IF NOT EXISTS vector SCHEMA public"
docker exec "$NAME" sh -c "pg_restore -U $DB_USER -d $DB_NAME --no-owner --no-privileges /tmp/kzai.dump 2>&1; rm -f /tmp/kzai.dump" \
  | grep -vE 'schema "public" already exists|CREATE SCHEMA public|errors ignored on restore|^[[:space:]]*$' || true

docker exec "$NAME" psql -U "$DB_USER" -d "$DB_NAME" -X -At \
  -c "select 'tables: ' || count(*) from pg_tables where schemaname = 'public'" \
  -c "select 'latest crowd day: ' || max(simulation_date) from crowd_runs" \
  -c "select 'alembic: ' || version_num from alembic_version"
echo "local copy refreshed: $NAME on 127.0.0.1:$DB_PORT"
