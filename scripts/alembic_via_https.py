"""``alembic upgrade head`` over HTTPS — for containers that cannot open TCP to Supabase.

Claude Code cloud sessions only get HTTPS egress, so ``alembic upgrade head`` (asyncpg,
port 5432/6543) cannot reach the production database. Alembic's offline mode renders the
pending migrations to plain SQL — including the ``alembic_version`` update and the
``BEGIN``/``COMMIT`` wrapper — and the Supabase Management API executes that SQL over
HTTPS. One request is one transaction, so a failed migration leaves the version untouched.

Usage (from the repo root, with SUPABASE_ACCESS_TOKEN and SUPABASE_PROJECT_URL set)::

    python scripts/alembic_via_https.py            # dry run: prints the SQL it would apply
    python scripts/alembic_via_https.py --apply    # applies it

Limits: offline mode renders DDL only. A migration that reads data through
``op.get_bind()`` cannot be rendered — run that one from a host with TCP access
(your machine or a GitHub Actions job). Both paths update the same ``alembic_version``
row, so they can be mixed freely, just never concurrently. See AGENTS.md, Cloud Sessions.
"""
from __future__ import annotations

import os
import subprocess
import sys

import httpx

MGMT_API = "https://api.supabase.com/v1/projects/{ref}/database/query"


def _project_ref() -> str:
    url = os.environ.get("SUPABASE_PROJECT_URL", "")
    if not url:
        sys.exit("SUPABASE_PROJECT_URL is not set")
    return url.split("//")[-1].split(".")[0]


def _query(sql: str) -> list[dict]:
    token = os.environ.get("SUPABASE_ACCESS_TOKEN")
    if not token:
        sys.exit("SUPABASE_ACCESS_TOKEN is not set")
    response = httpx.post(
        MGMT_API.format(ref=_project_ref()),
        headers={"Authorization": f"Bearer {token}"},
        json={"query": sql},
        timeout=120,
    )
    response.raise_for_status()
    return response.json()


def main(argv: list[str]) -> int:
    apply = "--apply" in argv
    current = _query("select version_num from alembic_version")[0]["version_num"]
    head = subprocess.check_output(["alembic", "heads"], text=True).split()[0]
    print(f"supabase at {current}, repo head {head}")
    if current == head:
        print("nothing to do")
        return 0

    sql = subprocess.check_output(
        ["alembic", "-q", "upgrade", f"{current}:head", "--sql"], text=True
    )
    if not apply:
        print(sql)
        print("-- dry run; re-run with --apply to execute", file=sys.stderr)
        return 0

    print(f"applying {len(sql.splitlines())} lines ...")
    _query(sql)
    now = _query("select version_num from alembic_version")[0]["version_num"]
    print(f"supabase now at {now}")
    return 0 if now == head else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
