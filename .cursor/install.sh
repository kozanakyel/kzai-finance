#!/usr/bin/env bash
# Cursor cloud bootstrap for the kzai-finance monorepo.
#
# Required (a failure stops the script):
#   1. Python 3.11, matching kzai/Dockerfile and kirke/Dockerfile
#   2. kzai/.venv and kirke/.venv from each requirements.txt
#   3. Node 22 when the image does not already provide it
#   4. npm ci in kzai-site, kirke-site, and kzai-mcp (lockfiles; wrangler is a devDependency)
#
# Optional (a failure is logged and the rest continues):
#   5. Local Postgres, apt if possible, otherwise Docker when the daemon is already up
#   6. pgvector, Playwright's Chromium, and alembic upgrade head on the local databases
#
# Idempotent. Does not read or write secrets, .env, or any deploy workflow.
# Listens on 127.0.0.1 only. Dev databases use trust for localhost, so no password is stored.

set -euo pipefail

export DEBIAN_FRONTEND=noninteractive
export NEEDRESTART_MODE=a
export PIP_DISABLE_PIP_VERSION_CHECK=1

apt_install() {
  sudo apt-get install -y -o Dpkg::Options::=--force-confdef -o Dpkg::Options::=--force-confold "$@"
}

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

KZAI_URL="postgresql://postgres@127.0.0.1:5432/kzai"
KZAI_DEFAULT_URL="postgresql://postgres@127.0.0.1:5432/postgres"
KIRKE_URL="postgresql://kirke@127.0.0.1:5443/kirke"

warn() {
  echo "WARN: $*" >&2
}

# Run a function with set -e even when the caller is inside if/elif.
run_checked() {
  (
    set -euo pipefail
    "$@"
  )
}

if ! command -v npm >/dev/null 2>&1 && [ -d "${HOME}/.nvm/versions/node" ]; then
  nvm_bin="$(find "${HOME}/.nvm/versions/node" -maxdepth 2 -type d -name bin | sort | tail -1 || true)"
  if [ -n "${nvm_bin}" ]; then
    export PATH="${nvm_bin}:${PATH}"
  fi
fi

ensure_python311() {
  if command -v python3.11 >/dev/null 2>&1; then
    return 0
  fi
  # Ubuntu 24.04's own archive has 3.12 only. Use the distro package when a
  # base image provides it; otherwise install CPython 3.11 with uv.
  if apt-cache show python3.11 >/dev/null 2>&1; then
    apt_install python3.11 python3.11-venv python3.11-dev
  fi
  if command -v python3.11 >/dev/null 2>&1; then
    return 0
  fi
  echo "==> CPython 3.11 is not in apt; installing it with uv"
  if ! command -v uv >/dev/null 2>&1; then
    curl -LsSf https://astral.sh/uv/install.sh | env UV_INSTALL_DIR="${HOME}/.local/bin" UV_NO_MODIFY_PATH=1 sh
    sudo ln -sfn "${HOME}/.local/bin/uv" /usr/local/bin/uv
    sudo ln -sfn "${HOME}/.local/bin/uvx" /usr/local/bin/uvx
    hash -r
  fi
  uv python install 3.11
  local py
  py="$(uv python find 3.11)"
  sudo ln -sfn "${py}" /usr/local/bin/python3.11
  hash -r
  command -v python3.11 >/dev/null 2>&1
}

echo "==> Python 3.11 (kzai/Dockerfile and kirke/Dockerfile)"
sudo apt-get update
apt_install build-essential libpq-dev ca-certificates curl
ensure_python311
python3.11 -V

install_node_22() {
  local version="22.23.4"
  local tmp
  tmp="$(mktemp -d)"
  echo "==> installing Node ${version} into /usr/local"
  curl -fsSL "https://nodejs.org/dist/v${version}/SHASUMS256.txt" -o "${tmp}/SHASUMS256.txt"
  curl -fsSL "https://nodejs.org/dist/v${version}/node-v${version}-linux-x64.tar.xz" -o "${tmp}/node.tar.xz"
  (
    cd "${tmp}"
    grep " node-v${version}-linux-x64.tar.xz\$" SHASUMS256.txt | sha256sum -c -
  )
  sudo tar -xJf "${tmp}/node.tar.xz" -C /usr/local --strip-components=1 --no-same-owner
  rm -rf "${tmp}"
  hash -r
}

node_major=0
if command -v node >/dev/null 2>&1; then
  node_major="$(node -p 'Number(process.versions.node.split(".")[0])')"
fi
if [ "${node_major}" -lt 22 ] || ! command -v npm >/dev/null 2>&1; then
  install_node_22
fi

enable_local_trust() {
  local hba="$1"
  [ -f "${hba}" ] || return 0
  if sudo grep -q 'cursor-cloud-dev' "${hba}"; then
    return 0
  fi
  local tmp owner mode
  tmp="$(mktemp)"
  cat > "${tmp}" <<'EOF'
# cursor-cloud-dev: trust TCP from this machine only. No password is stored.
host all all 127.0.0.1/32 trust
host all all ::1/128 trust
EOF
  sudo cat "${hba}" >> "${tmp}"
  owner="$(sudo stat -c '%U:%G' "${hba}")"
  mode="$(sudo stat -c '%a' "${hba}")"
  sudo cp "${tmp}" "${hba}"
  sudo chown "${owner}" "${hba}"
  sudo chmod "${mode}" "${hba}"
  rm -f "${tmp}"
}

each_cluster() {
  sudo pg_lsclusters --no-header | while read -r ver name _port _status _owner _datadir _logfile; do
    [ -n "${ver}" ] || continue
    "$@" "${ver}" "${name}"
  done
}

start_cluster() {
  sudo pg_ctlcluster "$1" "$2" start || true
}

reload_cluster() {
  sudo pg_ctlcluster "$1" "$2" reload || true
}

trust_cluster() {
  enable_local_trust "/etc/postgresql/$1/$2/pg_hba.conf"
}

wait_port() {
  local port="$1"
  local i
  for i in $(seq 1 30); do
    if pg_isready -h 127.0.0.1 -p "${port}" -q; then
      return 0
    fi
    sleep 1
  done
  return 1
}

ensure_db() {
  local port="$1" db="$2" owner="$3"
  if sudo -u postgres psql -p "${port}" -d postgres -tAc "SELECT 1 FROM pg_database WHERE datname='${db}'" | grep -qx 1; then
    return 0
  fi
  sudo -u postgres psql -p "${port}" -d postgres -v ON_ERROR_STOP=1 -c "CREATE DATABASE \"${db}\" OWNER \"${owner}\""
}

setup_postgres_apt() {
  echo "==> local Postgres (apt)"
  apt_install postgresql postgresql-contrib
  local ver
  ver="$(sudo pg_lsclusters --no-header | awk 'NR==1 { print $1 }')"
  if [ -z "${ver}" ]; then
    warn "apt installed PostgreSQL but no cluster is listed"
    return 1
  fi
  apt_install "postgresql-${ver}-pgvector" || warn "postgresql-${ver}-pgvector is not available; the kzai vector migration may fail"

  if ! sudo pg_lsclusters --no-header | awk '{ print $3 }' | grep -qx 5432; then
    sudo pg_createcluster "${ver}" kzai --port 5432 --locale C.UTF-8 --start-conf auto
  fi
  if ! sudo pg_lsclusters --no-header | awk '{ print $3 }' | grep -qx 5443; then
    sudo pg_createcluster "${ver}" kirke --port 5443 --locale C.UTF-8 --start-conf auto
  fi

  each_cluster trust_cluster
  each_cluster start_cluster
  each_cluster reload_cluster
  wait_port 5432
  wait_port 5443

  sudo -u postgres psql -p 5443 -d postgres -v ON_ERROR_STOP=1 <<'SQL'
DO $$
BEGIN
  IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'kirke') THEN
    CREATE ROLE kirke LOGIN CREATEDB;
  ELSE
    ALTER ROLE kirke WITH LOGIN CREATEDB;
  END IF;
END
$$;
SQL
  ensure_db 5432 kzai postgres
  ensure_db 5432 postgres postgres
  ensure_db 5443 kirke kirke

  sudo -u postgres psql -p 5432 -d kzai -v ON_ERROR_STOP=1 -c "CREATE EXTENSION IF NOT EXISTS vector" \
    || warn "pgvector extension was not created on kzai"
  sudo -u postgres psql -p 5432 -d postgres -v ON_ERROR_STOP=1 -c "CREATE EXTENSION IF NOT EXISTS vector" \
    || warn "pgvector extension was not created on the default postgres database"
}

docker_pg() {
  local name="$1" host_port="$2" user="$3" db="$4"
  if docker ps -a --format '{{.Names}}' | grep -qx "${name}"; then
    docker start "${name}" >/dev/null
    return 0
  fi
  docker run -d --name "${name}" --restart unless-stopped \
    -p "127.0.0.1:${host_port}:5432" \
    -e POSTGRES_HOST_AUTH_METHOD=trust \
    -e POSTGRES_USER="${user}" \
    -e POSTGRES_DB="${db}" \
    -v "${name}:/var/lib/postgresql/data" \
    pgvector/pgvector:pg16 >/dev/null
}

setup_postgres_docker() {
  echo "==> local Postgres (docker fallback)"
  if ! command -v docker >/dev/null 2>&1 || ! docker info >/dev/null 2>&1; then
    return 1
  fi
  docker_pg kzai-dev-pg 5432 postgres kzai
  docker_pg kirke-dev-pg 5443 kirke kirke
  wait_port 5432
  wait_port 5443
  docker exec kzai-dev-pg psql -U postgres -d kzai -v ON_ERROR_STOP=1 -c "CREATE EXTENSION IF NOT EXISTS vector" \
    || warn "pgvector extension was not created in the kzai container"
  docker exec kzai-dev-pg psql -U postgres -d postgres -c "SELECT 1" >/dev/null 2>&1 \
    || docker exec kzai-dev-pg psql -U postgres -d kzai -c "SELECT 1" >/dev/null
}

postgres_ready=0
if run_checked setup_postgres_apt; then
  postgres_ready=1
elif ! command -v pg_lsclusters >/dev/null 2>&1 && run_checked setup_postgres_docker; then
  postgres_ready=1
else
  warn "local Postgres is unavailable; Python and Node installs continue"
fi

make_venv() {
  local dir="$1"
  local py="${dir}/.venv/bin/python"
  if [ ! -x "${py}" ] || ! "${py}" -c 'import sys; raise SystemExit(0 if sys.version_info[:2] == (3, 11) else 1)'; then
    rm -rf "${dir}/.venv"
    python3.11 -m venv "${dir}/.venv"
  fi
  "${dir}/.venv/bin/pip" install --upgrade pip
  "${dir}/.venv/bin/pip" install -r "${dir}/requirements.txt"
}

echo "==> Python virtualenvs"
make_venv kzai
make_venv kirke

echo "==> Node dependencies"
for dir in kzai-site kirke-site kzai-mcp; do
  echo "==> npm ci ${dir}"
  (cd "${dir}" && npm ci --no-audit --no-fund)
  test -x "${dir}/node_modules/.bin/wrangler"
done

if ! sudo DEBIAN_FRONTEND=noninteractive kirke/.venv/bin/python -m playwright install-deps chromium; then
  warn "Playwright system libraries were not installed"
fi
if ! timeout 900 kirke/.venv/bin/python -m playwright install chromium; then
  warn "Playwright Chromium was not installed"
fi

migrate_local() {
  echo "==> alembic on local dev databases"
  (
    cd "${ROOT}/kzai"
    DATABASE_URL="${KZAI_URL}" .venv/bin/alembic upgrade head
    DATABASE_URL="${KZAI_DEFAULT_URL}" .venv/bin/alembic upgrade head
  ) || warn "kzai alembic upgrade failed"
  (
    cd "${ROOT}/kirke"
    .venv/bin/alembic -x "url=${KIRKE_URL}" upgrade head
  ) || warn "kirke alembic upgrade failed"
}

if [ "${postgres_ready}" -eq 1 ]; then
  migrate_local
fi

echo "---- cursor env summary ----"
kzai/.venv/bin/python -V
kirke/.venv/bin/python -V
node -v
npm -v
kzai-site/node_modules/.bin/wrangler --version
kirke-site/node_modules/.bin/wrangler --version
kzai-mcp/node_modules/.bin/wrangler --version
if pg_isready -h 127.0.0.1 -p 5432 -q; then echo "postgres 5432 ready"; else echo "postgres 5432 not ready"; fi
if pg_isready -h 127.0.0.1 -p 5443 -q; then echo "postgres 5443 ready"; else echo "postgres 5443 not ready"; fi
echo "install finished"
