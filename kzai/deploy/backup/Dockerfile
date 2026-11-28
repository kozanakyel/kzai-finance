# The backup container: pg_dump for Postgres 17, rclone to reach Cloudflare R2, and
# supercronic to run it once a night. Small on purpose; built on the server by compose.
FROM postgres:17-alpine

RUN apk add --no-cache rclone supercronic curl tzdata

COPY backup.sh restore-drill.sh /usr/local/bin/
COPY crontab /etc/backup/crontab
RUN chmod +x /usr/local/bin/backup.sh /usr/local/bin/restore-drill.sh

USER postgres
ENTRYPOINT []
CMD ["supercronic", "/etc/backup/crontab"]
