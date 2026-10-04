"""Audit crowd runs stored before plan 019 stage 0 wrote an audit with every run.

For each stored run the inputs are rebuilt from stored rows (wallet before, the
run's market and sentiment, the stored paper, social signals from the previous run)
and checked against the checklist that run was given (``rule_version_for``). Only
``crowd_run_audits`` is written — an upsert of derived numbers; ``crowd_runs`` and
``persona_days`` are read, never touched. A second run rewrites the same rows.

    python scripts/backfill_crowd_run_audits.py --population btc-v1            # dry run
    python scripts/backfill_crowd_run_audits.py --population btc-v1 --apply
"""
from __future__ import annotations

import argparse
import asyncio
import hashlib
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from ai.chains.crowd_simulation_chain import audit_day, rebuild_payloads  # noqa: E402
from ai.chains.daily_newspaper_chain import digest_or_none  # noqa: E402
from ai.evaluation.checklist_audit import rule_version_for  # noqa: E402
from ai.prompts.simulation.persona_prompts import build_persona_user_prompt  # noqa: E402
from infra.db.store import DataStore  # noqa: E402


async def main(population_id: str, symbol: str, apply: bool) -> int:
    store = DataStore()
    await store.initialize()
    personas = await store.fetch_personas(population_id)
    runs = await store.fetch_all_crowd_runs(population_id, symbol)
    if not personas or not runs:
        print(f"nothing stored for {population_id!r} / {symbol}")
        return 1

    days_by_run = {r.run_id: await store.fetch_persona_days(r.run_id) for r in runs}
    total = matched = 0
    for run in runs:
        # The chain's carry-forward rule: the newest run of the newest earlier day,
        # among runs that existed when this one was generated.
        earlier = [r for r in runs if r.simulation_date < run.simulation_date and r.generated_at < run.generated_at]
        yesterday = {}
        if earlier:
            last_day = max(r.simulation_date for r in earlier)
            prev = max((r for r in earlier if r.simulation_date == last_day), key=lambda r: r.generated_at)
            yesterday = {d.persona_code: d for d in days_by_run[prev.run_id]}
        papers = await store.fetch_newspapers(symbol, run.simulation_date, run.simulation_date)
        digest = digest_or_none(papers[-1] if papers else None)

        day_records = days_by_run[run.run_id]
        payloads = rebuild_payloads(run, personas, day_records, yesterday, digest)
        identical = sum(
            1 for d in day_records
            if hashlib.sha256(build_persona_user_prompt(payloads[d.persona_code]).encode("utf-8")).hexdigest()
            == d.input_hash
        )
        audit = audit_day(run, personas, day_records, payloads, rule_version_for(run.generated_at))
        total += audit.n_evaluated
        matched += audit.n_match
        print(
            f"{run.simulation_date} {run.mode:6} {run.generated_at:%H:%M} checklist {audit.rule_version} · "
            f"match {audit.n_match}/{audit.n_evaluated} · judgement {audit.n_judgement} · "
            f"could buy {audit.n_can_buy} · could sell {audit.n_can_sell} · inputs identical {identical}/{len(day_records)}"
        )
        if apply:
            await store.upsert_crowd_run_audit(audit)

    share = f"{matched / total:.1%}" if total else "n/a"
    print(f"{len(runs)} runs · {matched}/{total} decisions reproduced ({share}) · {'stored' if apply else 'dry run'}")
    return 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--population", default="btc-v1")
    parser.add_argument("--symbol", default="BTCUSDT")
    parser.add_argument("--apply", action="store_true", help="write crowd_run_audits (default: dry run)")
    args = parser.parse_args()
    sys.exit(asyncio.run(main(args.population, args.symbol, args.apply)))
