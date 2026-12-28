#!/bin/sh
# Prove the backup in R2 can be restored: download it, restore it into a scratch database
# next to the live one, compare every table's row count with the live database, then drop
# the scratch database. The live database is only read.
#
#   docker compose exec backup restore-drill.sh [name]      # name defaults to kzai
set -eu

export RCLONE_CONFIG_R2_TYPE=s3
export RCLONE_CONFIG_R2_PROVIDER=Cloudflare
export RCLONE_CONFIG_R2_ENDPOINT="$R2_ENDPOINT"
export RCLONE_CONFIG_R2_ACCESS_KEY_ID="$R2_ACCESS_KEY_ID"
export RCLONE_CONFIG_R2_SECRET_ACCESS_KEY="$R2_SECRET_ACCESS_KEY"
export RCLONE_S3_NO_CHECK_BUCKET=true

name=${1:-kzai}
live=""
for target in $BACKUP_TARGETS; do
    listed=${target%%=*}
    [ "${listed#\?}" = "$name" ] && live=${target#*=}
done
[ -n "$live" ] || { echo "no target named $name in BACKUP_TARGETS"; exit 1; }

remote="r2:${R2_BACKUP_BUCKET}/daily"
day=$(rclone lsf "$remote" --dirs-only | sort | tail -1)
[ -n "$day" ] || { echo "no backup found in R2"; exit 1; }
work=$(mktemp -d)
rclone copy "$remote/${day}${name}.dump" "$work"
echo "downloaded daily/${day}${name}.dump: $(wc -c < "$work/$name.dump") bytes"

scratch="${name}_restore_drill"
base=${live%/*}
psql "$live" -X -q -v ON_ERROR_STOP=1 -c "DROP DATABASE IF EXISTS ${scratch}" -c "CREATE DATABASE ${scratch}" \
    -c "REVOKE CONNECT, TEMPORARY ON DATABASE ${scratch} FROM PUBLIC"   # a copy is no more open than the original
# only the databases that use pgvector have it installed
psql "$base/$scratch" -X -q -c "CREATE EXTENSION IF NOT EXISTS vector SCHEMA public" >/dev/null 2>&1 || true
pg_restore -d "$base/$scratch" --no-owner --no-privileges "$work/$name.dump" 2>&1 \
    | grep -v 'schema "public" already exists' | grep -v 'CREATE SCHEMA public' \
    | grep -vE 'errors ignored on restore|^\s*$' || true

counts="select format('select %L, count(*) from %I.%I', n.nspname || '.' || c.relname, n.nspname, c.relname)
from pg_class c join pg_namespace n on n.oid = c.relnamespace
where c.relkind = 'r' and n.nspname not in ('pg_catalog', 'information_schema') order by 1 \gexec"
echo "$counts" | psql "$live" -X -q -At -F' ' > "$work/live.txt"
echo "$counts" | psql "$base/$scratch" -X -q -At -F' ' > "$work/restored.txt"

psql "$live" -X -q -c "DROP DATABASE ${scratch}"
tables=$(wc -l < "$work/restored.txt")
rows=$(awk '{s += $2} END {print s}' "$work/restored.txt")
if diff "$work/live.txt" "$work/restored.txt" > "$work/diff.txt"; then
    echo "restore drill OK: $tables tables, $rows rows, every table matches the live database"
else
    echo "restore drill: $tables tables, $rows rows restored; tables that differ from live (rows written since the backup show up here):"
    cat "$work/diff.txt"
fi
rm -rf "$work"
