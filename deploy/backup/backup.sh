#!/bin/sh
# Dump every database in BACKUP_TARGETS and keep exactly one backup in R2.
#
#   BACKUP_TARGETS   "name=postgresql://user:pw@host:5432/db ..." (space separated)
#   R2_BACKUP_BUCKET bucket name; R2_ENDPOINT, R2_ACCESS_KEY_ID, R2_SECRET_ACCESS_KEY
#
# R2 ends up holding daily/<UTC date>/<name>.dump for the latest night only. The new
# folder is uploaded and checked first; only then are the older folders removed, so
# there is never a moment without a backup. A failure mails DAILY_MAIL_TO (if Resend is
# configured) and leaves the previous backup where it was.
set -eu

export RCLONE_CONFIG_R2_TYPE=s3
export RCLONE_CONFIG_R2_PROVIDER=Cloudflare
export RCLONE_CONFIG_R2_ENDPOINT="$R2_ENDPOINT"
export RCLONE_CONFIG_R2_ACCESS_KEY_ID="$R2_ACCESS_KEY_ID"
export RCLONE_CONFIG_R2_SECRET_ACCESS_KEY="$R2_SECRET_ACCESS_KEY"
export RCLONE_S3_NO_CHECK_BUCKET=true

day=$(date -u +%F)
remote="r2:${R2_BACKUP_BUCKET}/daily"
work=$(mktemp -d)

fail() {
    echo "backup FAILED: $1"
    if [ -n "${RESEND_API_KEY:-}" ] && [ -n "${DAILY_MAIL_TO:-}" ]; then
        curl -fsS -m 30 https://api.resend.com/emails \
            -H "Authorization: Bearer ${RESEND_API_KEY}" -H "Content-Type: application/json" \
            -d "{\"from\":\"KZAI Finance <daily@kzai.org>\",\"to\":[\"${DAILY_MAIL_TO}\"],\"subject\":\"KZAI backup FAILED ${day}\",\"text\":\"The nightly backup failed: $1. The previous backup in R2 was left in place.\"}" \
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

rclone copy "$work" "$remote/$day" || fail "upload to R2"
rclone check "$work" "$remote/$day" --one-way || fail "the copy in R2 does not match the dump"

# One database down must not cost the others tonight's backup, and the older folders stay:
# they hold the last good dump of whatever failed.
[ -z "$failed" ] || fail "could not dump:$failed. The others are in daily/$day; older backups were kept"

# keep only tonight's folder
for old in $(rclone lsf "$remote" --dirs-only); do
    [ "$old" = "$day/" ] && continue
    rclone purge "$remote/$old" || fail "removing the older backup $old"
    echo "removed older backup ${old%/}"
done

echo "backup done: $(rclone lsf "$remote/$day" | tr '\n' ' ')in daily/$day"
rm -rf "$work"
