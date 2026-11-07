"""Mirror the crowd tables between production and the local Postgres over HTTPS.

Claude Code cloud sessions only get HTTPS egress, so a backfill that needs asyncpg
(``scripts/backfill_crowd_run_audits.py`` and its successors) cannot run against the
production database. This script closes the gap in two steps, both through the Supabase
Management API (one HTTPS request = one transaction):

    python scripts/crowd_mirror_via_https.py pull                 # production -> local (read-only on production)
    python scripts/backfill_crowd_run_audits.py --population crowd-v1 --apply   # computes on the local copy
    python scripts/crowd_mirror_via_https.py push-audits          # dry run: counts the rows it would upsert
    python scripts/crowd_mirror_via_https.py push-audits --apply  # local crowd_run_audits -> production

``pull`` copies ``prices``, ``sentiments``, ``personas``, ``daily_newspapers``, ``crowd_runs`` and
``persona_days`` for one population and symbol, plus the plan 019 tables a judging
population's replay reads (``persona_messages``, ``persona_beliefs``, ``persona_tool_calls``),
so a replay can run locally (``scripts/model_trial.py``). It is lossless: json/jsonb columns travel as text and are cast back
locally, so numeric spelling (``1.10``) and key order match production byte for byte — the
rebuilt persona inputs then hash-match ``persona_days.input_hash`` exactly as they would on
production. ``--reset`` truncates the local copies (and ``crowd_run_audits``) first;
otherwise rows are inserted with ``ON CONFLICT DO NOTHING``.

``push-audits`` mirrors ``CrowdRunRepository.upsert_audit`` — ``ON CONFLICT (run_id,
rule_version) DO UPDATE`` on every other column — so production ends up with the same rows
the backfill wrote locally. Only ``crowd_run_audits`` is ever written on production; the
append-only tables are read, never touched. See AGENTS.md, Cloud Sessions.

Needs SUPABASE_ACCESS_TOKEN and SUPABASE_PROJECT_URL (Management API) and
SUPABASE_CONNECTION_STRING pointing at the local Postgres.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import os
import sys

import asyncpg
import httpx

MGMT_API = "https://api.supabase.com/v1/projects/{ref}/database/query"
PULL_TABLES = ("prices", "sentiments", "personas", "daily_newspapers", "crowd_runs", "persona_days")
# Plan 019: what a judging person reads on a replay (yesterday's posts, last beliefs, stored
# searches). Each references crowd_runs, so they load after it.
RUN_TABLES = ("persona_messages", "persona_beliefs", "persona_tool_calls")
AUDIT_TABLE = "crowd_run_audits"
AUDIT_KEYS = ("run_id", "rule_version")
JSON_TYPES = ("json", "jsonb")


def _project_ref() -> str:
    url = os.environ.get("SUPABASE_PROJECT_URL", "")
    if not url:
        sys.exit("SUPABASE_PROJECT_URL is not set")
    return url.split("//")[-1].split(".")[0]


def _local_dsn() -> str:
    dsn = os.environ.get("SUPABASE_CONNECTION_STRING", "")
    if "127.0.0.1" not in dsn and "localhost" not in dsn:
        sys.exit("SUPABASE_CONNECTION_STRING must point at the local Postgres (see AGENTS.md, Cloud Sessions)")
    return dsn.replace("postgresql+asyncpg://", "postgresql://")


def _query(sql: str) -> list[dict]:
    token = os.environ.get("SUPABASE_ACCESS_TOKEN")
    if not token:
        sys.exit("SUPABASE_ACCESS_TOKEN is not set")
    response = httpx.post(
        MGMT_API.format(ref=_project_ref()),
        headers={"Authorization": f"Bearer {token}"},
        json={"query": sql},
        timeout=300,
    )
    response.raise_for_status()
    return response.json()


async def _columns(conn: asyncpg.Connection, table: str) -> list[tuple[str, str]]:
    """Local columns that production also has. A column the local schema gained from a
    migration production has not run yet is left out, so it takes its local default."""
    rows = await conn.fetch(
        "select column_name, data_type from information_schema.columns "
        "where table_schema = 'public' and table_name = $1 order by ordinal_position",
        table,
    )
    remote = {
        r["column_name"] for r in _query(
            f"select column_name from information_schema.columns where table_schema = 'public' and table_name = '{table}'"
        )
    }
    return [(r["column_name"], r["data_type"]) for r in rows if r["column_name"] in remote]


def _select_as_text(cols: list[tuple[str, str]], table: str, where: str) -> str:
    parts = [f'"{c}"::text as "{c}"' if t in JSON_TYPES else f'"{c}"' for c, t in cols]
    return f"select {', '.join(parts)} from {table} where {where}"


def _recordset_parts(cols: list[tuple[str, str]]) -> tuple[str, str, str]:
    names = ", ".join(f'"{c}"' for c, _ in cols)
    casts = ", ".join(f'"{c}"::{t}' if t in JSON_TYPES else f'"{c}"' for c, t in cols)
    staging = ", ".join(f'"{c}" {"text" if t in JSON_TYPES else t}' for c, t in cols)
    return names, casts, staging


async def _load_local(conn: asyncpg.Connection, table: str, cols: list[tuple[str, str]], data: list[dict]) -> int:
    if not data:
        return 0
    names, casts, staging = _recordset_parts(cols)
    before = await conn.fetchval(f"select count(*) from {table}")
    await conn.execute(
        f"insert into {table} ({names}) select {casts} from json_to_recordset($1::json) as x({staging}) "
        "on conflict do nothing",
        json.dumps(data, ensure_ascii=False),
    )
    return await conn.fetchval(f"select count(*) from {table}") - before


async def pull(population_id: str, symbol: str, reset: bool) -> int:
    conn = await asyncpg.connect(_local_dsn())
    try:
        if reset:
            await conn.execute(f"truncate {', '.join(RUN_TABLES)}, persona_days, {AUDIT_TABLE}, crowd_runs, "
                               "daily_newspapers, personas, prices, sentiments")
            print("local crowd tables truncated")
        cols = {t: await _columns(conn, t) for t in PULL_TABLES + RUN_TABLES}

        for table in ("prices", "sentiments"):   # the inputs a replay reads; small
            n = await _load_local(conn, table, cols[table], _query(_select_as_text(cols[table], table, f"symbol = '{symbol}'")))
            print(f"{table} +{n}")

        n = await _load_local(conn, "personas", cols["personas"],
                              _query(_select_as_text(cols["personas"], "personas", f"population_id = '{population_id}'")))
        print(f"personas +{n}")

        dates = [r["date"] for r in _query(f"select date from daily_newspapers where symbol = '{symbol}' order by date")]
        n = 0
        for i in range(0, len(dates), 5):  # payloads are large; a few papers per request
            chunk = ", ".join(f"'{d}'" for d in dates[i : i + 5])
            n += await _load_local(conn, "daily_newspapers", cols["daily_newspapers"],
                                   _query(_select_as_text(cols["daily_newspapers"], "daily_newspapers",
                                                          f"symbol = '{symbol}' and date in ({chunk})")))
        print(f"daily_newspapers +{n} of {len(dates)}")

        runs = _query(_select_as_text(cols["crowd_runs"], "crowd_runs",
                                      f"population_id = '{population_id}' and symbol = '{symbol}'"))
        n = await _load_local(conn, "crowd_runs", cols["crowd_runs"], runs)
        print(f"crowd_runs +{n} of {len(runs)}")

        n = 0
        for run in runs:  # one request per run: 36 rows with four JSONB columns each
            n += await _load_local(conn, "persona_days", cols["persona_days"],
                                   _query(_select_as_text(cols["persona_days"], "persona_days", f"run_id = '{run['run_id']}'")))
        print(f"persona_days +{n}")

        for table in RUN_TABLES:
            n = await _load_local(conn, table, cols[table],
                                  _query(_select_as_text(cols[table], table,
                                                         f"population_id = '{population_id}' and symbol = '{symbol}'")))
            print(f"{table} +{n}")

        for table in PULL_TABLES + RUN_TABLES:
            print(f"local {table}: {await conn.fetchval(f'select count(*) from {table}')} rows")
    finally:
        await conn.close()
    return 0


async def push_audits(population_id: str, symbol: str, apply: bool) -> int:
    conn = await asyncpg.connect(_local_dsn())
    try:
        cols = await _columns(conn, AUDIT_TABLE)
        select = ", ".join(f'"{c}"::text as "{c}"' if t in JSON_TYPES else f'"{c}"' for c, t in cols)
        rows = [dict(r) for r in await conn.fetch(
            f"select {select} from {AUDIT_TABLE} where population_id = $1 and symbol = $2 "
            "order by simulation_date, computed_at",
            population_id, symbol,
        )]
    finally:
        await conn.close()
    if not rows:
        print(f"no local {AUDIT_TABLE} rows for {population_id!r} / {symbol}")
        return 1

    payload = json.dumps(rows, ensure_ascii=False, default=str)
    if "$json$" in payload:
        sys.exit("payload contains the dollar-quote tag")
    names, casts, staging = _recordset_parts(cols)
    updates = ", ".join(f'"{c}" = excluded."{c}"' for c, _ in cols if c not in AUDIT_KEYS)
    sql = (
        f"insert into {AUDIT_TABLE} ({names}) select {casts} from json_to_recordset($json${payload}$json$::json) "
        f"as x({staging}) on conflict ({', '.join(AUDIT_KEYS)}) do update set {updates}"
    )
    print(f"{len(rows)} local audit rows · {len(sql)} bytes of SQL")
    if not apply:
        print("-- dry run; re-run with --apply to upsert into production", file=sys.stderr)
        return 0
    _query(sql)
    prod = _query(
        f"select simulation_date, rule_version, n_evaluated, n_match, n_can_buy, n_can_sell from {AUDIT_TABLE} "
        f"where population_id = '{population_id}' and symbol = '{symbol}' order by simulation_date, computed_at"
    )
    for r in prod:
        print(f"{r['simulation_date']} checklist {r['rule_version']} · match {r['n_match']}/{r['n_evaluated']} · "
              f"could buy {r['n_can_buy']} · could sell {r['n_can_sell']}")
    print(f"production {AUDIT_TABLE}: {len(prod)} rows for {population_id} / {symbol}")
    return 0


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("command", choices=("pull", "push-audits"))
    parser.add_argument("--population", default="crowd-v1")
    parser.add_argument("--symbol", default="BTCUSDT")
    parser.add_argument("--reset", action="store_true", help="pull: truncate the local crowd tables first")
    parser.add_argument("--apply", action="store_true", help="push-audits: write to production (default: dry run)")
    args = parser.parse_args(argv)
    if args.command == "pull":
        return asyncio.run(pull(args.population, args.symbol, args.reset))
    return asyncio.run(push_audits(args.population, args.symbol, args.apply))


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
