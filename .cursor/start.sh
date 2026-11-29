#!/usr/bin/env bash
# Start local Postgres on every cloud-agent boot. Dependency installs stay in install.sh.
# Nothing here reads or writes secrets. A missing optional database does not mask other output.

set -u

port_open() {
  local port="$1"
  if command -v pg_isready >/dev/null 2>&1; then
    pg_isready -h 127.0.0.1 -p "${port}" -q
    return
  fi
  timeout 1 bash -c "echo >/dev/tcp/127.0.0.1/${port}" >/dev/null 2>&1
}

ready() {
  port_open 5432 && port_open 5443
}

if command -v pg_lsclusters >/dev/null 2>&1; then
  sudo pg_lsclusters --no-header | while read -r ver name _port _status _owner _datadir _logfile; do
    [ -n "${ver}" ] || continue
    sudo pg_ctlcluster "${ver}" "${name}" start || true
  done
fi

if command -v docker >/dev/null 2>&1; then
  docker start kzai-dev-pg >/dev/null 2>&1 || true
  docker start kirke-dev-pg >/dev/null 2>&1 || true
fi

for _ in $(seq 1 30); do
  if ready; then
    echo "start: local postgres is ready on 127.0.0.1:5432 (kzai) and 127.0.0.1:5443 (kirke)"
    exit 0
  fi
  sleep 1
done

if command -v pg_lsclusters >/dev/null 2>&1; then
  echo "start: WARN local postgres did not become ready" >&2
  exit 1
fi

if command -v docker >/dev/null 2>&1 && docker ps -a --format '{{.Names}}' 2>/dev/null | grep -Eq '^(kzai-dev-pg|kirke-dev-pg)$'; then
  echo "start: WARN docker postgres containers did not become ready" >&2
  exit 1
fi

echo "start: postgres is not installed; skipping"
exit 0
