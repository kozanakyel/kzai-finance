"""The agency gate: replay stored days and measure whether people decide.

    python scripts/agency_gate.py --population crowd-v2 --from 2026-09-29 --to 2026-10-02 \
        --retest 2 --ablation --swap --cohort cautious_investor

For each day: one base replay, ``--retest`` extra samples of the same input, one replay
with the paper removed (``--ablation``), one with same-cohort cards swapped (``--swap``).
Every replay calls the models (about $0.03–0.09 each); NOTHING IS STORED — the runs are
captured in memory through a store wrapper, so the record keeps only real days. The base
replays are chained day to day (wallets carry forward) so reflexes and deposits behave as
they would in the record. Prints ``app/evaluation/agency.py::AgencyReport.table()`` for the
cohort asked for and for everyone, and writes the rows as JSON with ``--json-out``.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

import app.crowd.chain as chain  # noqa: E402
from app.crowd.population import JudgementStack  # noqa: E402
from app.market import load_day  # noqa: E402
from app.crowd.config import DEFAULT_POPULATION_ID  # noqa: E402
from app.evaluation.agency import build_report  # noqa: E402
from app.infra.db.store import DataStore  # noqa: E402


class CapturingStore:
    """Reads go to the real store; writes stay in memory. Persona states carry forward
    from the captured base runs so a replay range chains like the record does."""

    def __init__(self, inner: DataStore, population_id: str) -> None:
        self.inner = inner
        self.population_id = population_id
        self.runs: list = []          # (record, days) kept as the chained history
        self.audits: list = []
        self.scratch: list = []       # (record, days) of variant runs, not carried forward
        self.carry = True

    def __getattr__(self, name):
        return getattr(self.inner, name)

    async def fetch_latest_persona_states(self, population_id, symbol, before_date):
        latest = {}
        for record, days in sorted(self.runs, key=lambda x: (x[0].simulation_date, x[0].generated_at)):
            if record.simulation_date < before_date:
                latest.update({d.persona_code: d for d in days})
        return latest

    async def fetch_crowd_runs(self, population_id, symbol, start, end):
        return [r for r, _ in self.runs if start <= r.simulation_date <= end]

    async def append_crowd_run(self, record, days):
        (self.runs if self.carry else self.scratch).append((record, list(days)))

    async def upsert_crowd_run_audit(self, audit):
        if self.carry:
            self.audits.append(audit)


def _parse_date(value: str) -> date:
    return datetime.strptime(value, "%Y-%m-%d").date()


def _pairs(stack: JudgementStack, cohort: str | None) -> list[tuple[str, str]]:
    """Same-cohort pairs, adjacent by code, whose cards are swapped."""
    by_arch: dict[str, list[str]] = {}
    for code, home in sorted(stack.homes.items()):
        if cohort and home.spec.archetype != cohort:
            continue
        by_arch.setdefault(home.spec.archetype, []).append(code)
    pairs = []
    for codes in by_arch.values():
        for i in range(0, len(codes) - 1, 2):
            pairs.append((codes[i], codes[i + 1]))
    return pairs


async def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--population", default=DEFAULT_POPULATION_ID)
    parser.add_argument("--symbol", default="BTCUSDT")
    parser.add_argument("--from", dest="start", type=_parse_date, required=True)
    parser.add_argument("--to", dest="end", type=_parse_date, required=True)
    parser.add_argument("--retest", type=int, default=0, help="extra samples of the same day")
    parser.add_argument("--ablation", action="store_true", help="replay each day with my_pages = null")
    parser.add_argument("--swap", action="store_true", help="replay each day with same-cohort cards swapped")
    parser.add_argument("--cohort", default=None, help="archetype to report first (the pilot)")
    parser.add_argument("--json-out", default=None)
    args = parser.parse_args(argv)

    inner = DataStore()
    await inner.initialize()
    store = CapturingStore(inner, args.population)
    prices = await inner.fetch_all_prices(args.symbol)

    retest: dict[date, list] = {}
    ablations: dict[date, list] = {}
    swaps: dict[date, tuple[list, list]] = {}
    costs: list[float] = []
    day = args.start
    while day <= args.end:
        store.carry = True
        record = await chain.run_crowd_day(args.symbol, day, store, population_id=args.population, narrate=False)
        if record is None:
            print(f"{day}: no close stored")
            day += timedelta(days=1)
            continue
        costs.append(record.cost_usd)
        print(f"{day} base   B/S/H {record.heads_buy}/{record.heads_sell}/{record.heads_hold} belief {record.belief_balance} "
              f"reflex {record.n_reflex_orders} fallback {record.n_fallback} cost ${record.cost_usd:.4f}")
        store.carry = False
        for i in range(args.retest):
            r = await chain.run_crowd_day(args.symbol, day, store, population_id=args.population, narrate=False)
            costs.append(r.cost_usd)
            retest.setdefault(day, []).append(store.scratch[-1][1])
            print(f"{day} retest {i + 1} B/S/H {r.heads_buy}/{r.heads_sell}/{r.heads_hold} cost ${r.cost_usd:.4f}")
        if args.ablation:
            original = load_day.digest_or_none
            load_day.digest_or_none = lambda paper: None
            try:
                r = await chain.run_crowd_day(args.symbol, day, store, population_id=args.population, narrate=False)
            finally:
                load_day.digest_or_none = original
            costs.append(r.cost_usd)
            ablations[day] = store.scratch[-1][1]
            print(f"{day} no-paper B/S/H {r.heads_buy}/{r.heads_sell}/{r.heads_hold} cost ${r.cost_usd:.4f}")
        if args.swap:
            original_loader = chain.load_judgement_stack
            stack = original_loader(args.population)
            pairs = _pairs(stack, args.cohort)
            for a, b in pairs:
                stack.card_overrides[a] = stack.homes[b].card
                stack.card_overrides[b] = stack.homes[a].card
            chain.load_judgement_stack = lambda population_id: stack
            try:
                r = await chain.run_crowd_day(args.symbol, day, store, population_id=args.population, narrate=False)
            finally:
                chain.load_judgement_stack = original_loader
            costs.append(r.cost_usd)
            swaps[day] = (store.scratch[-1][1], pairs)
            print(f"{day} swapped  B/S/H {r.heads_buy}/{r.heads_sell}/{r.heads_hold} cost ${r.cost_usd:.4f} ({len(pairs)} pairs)")
        day += timedelta(days=1)

    base_runs = [(r.simulation_date, days) for r, days in store.runs]
    reports = []
    for cohort in ([args.cohort] if args.cohort else []) + [None]:
        report = build_report(args.population, base_runs, store.audits, prices, retest, ablations, swaps, costs, cohort)
        print(report.table())
        reports.append(report.model_dump(mode="json"))
    if args.json_out:
        Path(args.json_out).write_text(json.dumps(reports, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"total cost ${sum(costs):.4f} over {len(costs)} replays · nothing stored")
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main(sys.argv[1:])))
