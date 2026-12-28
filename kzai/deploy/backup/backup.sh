#!/bin/sh
# Dump every database in BACKUP_TARGETS and keep the last week of backups in R2.
#
#   BACKUP_TARGETS   "name=postgresql://user:pw@host:5432/db ..." (space separated); ?name=... is
#                    skipped while that database does not exist, any other missing one is a failure
#   R2_BACKUP_BUCKET bucket name; R2_ENDPOINT, R2_ACCESS_KEY_ID, R2_SECRET_ACCESS_KEY
#   BACKUP_KEEP_DAYS how many days of folders stay (default 7)
#
# R2 ends up holding daily/<UTC date>T<time>Z/<name>.dump, one folder per run. The bucket
# has a lock on daily/: a dump cannot be deleted or overwritten for seven days, whoever
# holds the key, so a run never reuses a folder and only folders older than the lock are
# removed. A failure mails DAILY_MAIL_TO (if Resend is configured) and removes nothing.
set -eu

export RCLONE_CONFIG_R2_TYPE=s3
export RCLONE_CONFIG_R2_PROVIDER=Cloudflare
export RCLONE_CONFIG_R2_ENDPOINT="$R2_ENDPOINT"
export RCLONE_CONFIG_R2_ACCESS_KEY_ID="$R2_ACCESS_KEY_ID"
export RCLONE_CONFIG_R2_SECRET_ACCESS_KEY="$R2_SECRET_ACCESS_KEY"
export RCLONE_S3_NO_CHECK_BUCKET=true

day=$(date -u +%F)
folder=$(date -u +%FT%H%MZ)
keep_days=${BACKUP_KEEP_DAYS:-7}
remote="r2:${R2_BACKUP_BUCKET}/daily"
work=$(mktemp -d)

fail() {
    echo "backup FAILED: $1"
    if [ -n "${RESEND_API_KEY:-}" ] && [ -n "${DAILY_MAIL_TO:-}" ]; then
        curl -fsS -m 30 https://api.resend.com/emails \
            -H "Authorization: Bearer ${RESEND_API_KEY}" -H "Content-Type: application/json" \
            -d "{\"from\":\"KZAI Finance <daily@kzai.org>\",\"to\":[\"${DAILY_MAIL_TO}\"],\"subject\":\"KZAI backup FAILED ${day}\",\"text\":\"The nightly backup failed: $1. The earlier backups in R2 were left in place.\"}" \
            >/dev/null || echo "could not send the failure mail"
    fi
    rm -rf "$work"
    exit 1
}

echo "backup start ${day}"
failed=""
for target in $BACKUP_TARGETS; do
    name=${target%%=*}
    url=${target#*=}
    case "$name" in \?*)
        name=${name#\?}
        if psql "$url" -X -c 'select 1' 2>&1 >/dev/null | grep -q 'database ".*" does not exist'; then
            echo "skipped $name: not created yet"
            continue
        fi ;;
    esac
    # a dump that cannot be listed cannot be restored
    if pg_dump "$url" -Fc -f "$work/$name.dump" && pg_restore -l "$work/$name.dump" >/dev/null; then
        echo "dumped $name: $(wc -c < "$work/$name.dump") bytes"
    else
        rm -f "$work/$name.dump"
        failed="$failed $name"
        echo "could not dump $name"
    fi
done
[ -n "$(ls -A "$work")" ] || fail "no database could be dumped:$failed"

rclone copy "$work" "$remote/$folder" || fail "upload to R2"
rclone check "$work" "$remote/$folder" --one-way || fail "the copy in R2 does not match the dump"

# One database down must not cost the others tonight's backup, and the older folders stay:
# they hold the last good dump of whatever failed.
[ -z "$failed" ] || fail "could not dump:$failed. The others are in daily/$folder; older backups were kept"

# Folders older than the lock go; everything younger stays (the bucket would refuse anyway).
# A folder's name starts with its date, so the first ten characters say how old it is.
cutoff=$(date -u -d "@$(( $(date -u +%s) - keep_days * 86400 ))" +%Y%m%d)
for old in $(rclone lsf "$remote" --dirs-only); do
    stamp=$(printf '%s' "$old" | cut -c1-10 | tr -d -)
    case "$stamp" in ''|*[!0-9]*) continue ;; esac
    [ "$stamp" -lt "$cutoff" ] || continue
    rclone purge "$remote/$old" || fail "removing the older backup $old"
    echo "removed older backup ${old%/}"
done

echo "backup done: $(rclone lsf "$remote/$folder" | tr '\n' ' ')in daily/$folder; $(rclone lsf "$remote" --dirs-only | wc -l) folders kept"
rm -rf "$work"
