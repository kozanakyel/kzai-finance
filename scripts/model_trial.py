"""Model trial: replay stored days with every person on one model, and the analyst on several.

    python scripts/model_trial.py --from 2026-10-05 --to 2026-10-07 \
        --persona-model anthropic:claude-haiku-5-5 --effort low \
        --analyst-models anthropic:claude-haiku-5-5,anthropic:claude-sonnet-5-5 \
        --out model-trial

Each day is replayed on its own from the stored record: the wallets, beliefs, messages and
stored searches before it are production's, and the market block is the one the stored run
recorded (``prices`` rows are revised after a run), so a Round A person sees the exact input the
production model saw (``same_input`` compares the two input hashes). Round B reads Round
A's posts, so its inputs differ once Round A's answers do. The analyst is run on the
stored production run of the day — the numbers its stored note explained — once per model.

NOTHING IS STORED: every write is captured in memory, as in ``scripts/agency_gate.py``.
Every replay calls the models. Writes ``<out>/<date>.json`` (each person side by side, all
notes) and ``<out>/summary.md``, and prints the summary.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import sys
import time
from datetime import date, datetime, timedelta
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

import ai.chains.crowd_simulation_chain as chain  # noqa: E402
from ai.chains.daily_newspaper_chain import digest_or_none  # noqa: E402
from ai.config.ai_settings import AI_SETTINGS  # noqa: E402
from ai.config.crowd_config import DEFAULT_POPULATION_ID  # noqa: E402
from ai.services.simulation.crowd_analyst_service import CrowdAnalystService  # noqa: E402
from core.crowd.calendar import run_mode  # noqa: E402
from core.domain.crowd import PersonaDayRecord  # noqa: E402
from core.llm.enums import ClaudeModelEnums  # noqa: E402
from infra.db.store import DataStore  # noqa: E402


class TrialStore:
    """Reads go to the real store; every write stays in memory. The roster comes back
    with each person's model swapped for the trial model, or only the people on
    ``swap_provider`` when it is set (the others keep their own model)."""

    def __init__(self, inner: DataStore, model_key: str, effort: str | None, swap_provider: str | None = None) -> None:
        self.inner = inner
        self.provider, self.model = model_key.split(":", 1)
        self.effort = effort
        self.swap_provider = swap_provider
        self.runs: list = []

    def __getattr__(self, name):
        return getattr(self.inner, name)

    async def fetch_personas(self, population_id):
        return [
            p.model_copy(update={"model_provider": self.provider, "model": self.model, "reasoning_effort": self.effort})
            if self.swap_provider in (None, p.model_provider) else p
            for p in await self.inner.fetch_personas(population_id)
        ]

    async def append_crowd_run(self, record, days):
        self.runs.append((record, list(days)))

    async def upsert_crowd_run_audit(self, *args, **kwargs):
        return None

    async def append_persona_messages(self, *args, **kwargs):
        return None

    async def append_persona_beliefs(self, *args, **kwargs):
        return None

    async def append_persona_tool_calls(self, *args, **kwargs):
        return None

    async def upsert_personas(self, *args, **kwargs):
        return None


def _parse_date(value: str) -> date:
    return datetime.strptime(value, "%Y-%m-%d").date()


def _side(d: PersonaDayRecord) -> dict:
    x = d.decision
    return {
        "model": d.model, "source": x.order_source, "action": x.action.value, "order_usd": round(d.order.usd, 2),
        "read": x.read, "conviction": x.conviction, "grounding_ok": x.grounding_ok,
        "fallback": x.fallback_reason if x.is_fallback else None, "n_evidence": len(x.evidence),
        "n_tool_calls": d.n_tool_calls, "tokens_in": d.tokens_in, "tokens_out": d.tokens_out,
        "cost_usd": d.cost_usd, "latency_s": d.latency_s,
        "journal": x.journal, "read_note": x.read_note, "post": x.post,
    }


def _asked(side: dict) -> bool:
    return side["source"] == "decision"


def _summary(rows: list[dict], who: str) -> dict:
    sides = [r[who] for r in rows]
    asked = [s for s in sides if _asked(s)]
    # One model for everyone must not turn a cohort into one voice (docs/notes/2026-09-18).
    actions: dict[str, set[str]] = {}
    for r in rows:
        if _asked(r[who]):
            actions.setdefault(r["archetype"], set()).add(r[who]["action"])
    return {
        "cohorts_unanimous": f"{sum(1 for a in actions.values() if len(a) == 1)}/{len(actions)}",
        "asked": len(asked),
        "fallback": sum(1 for s in asked if s["fallback"] and not s["fallback"].startswith("ungrounded")),
        "ungrounded": sum(1 for s in asked if s["fallback"] and s["fallback"].startswith("ungrounded")),
        "buy": sum(1 for s in sides if s["action"] == "BUY"),
        "sell": sum(1 for s in sides if s["action"] == "SELL"),
        "hold": sum(1 for s in sides if s["action"] == "HOLD"),
        "tokens_in": sum(s["tokens_in"] for s in asked),
        "tokens_out": sum(s["tokens_out"] for s in asked),
        "persona_cost_usd": round(sum(s["cost_usd"] for s in asked), 6),
        "mean_latency_s": round(sum(s["latency_s"] for s in asked) / len(asked), 2) if asked else None,
    }


async def _crowd(inner: DataStore, args, day: date, prod_run, prod_days: list[PersonaDayRecord]) -> dict | None:
    store = TrialStore(inner, args.persona_model, args.effort, args.swap_provider)
    # The market block production's people saw, not one rebuilt from today's `prices`:
    # the daily run re-upserts a rolling window of closes, so a stored day's close (and
    # the closes behind its RSI and 7d change) move after the run (10-05: -49.55 USD).
    # Rebuilt, every wallet is revalued and no input hash matches production's.
    market = chain._in_order(prod_run.payload.get("market") or {}, chain.MARKET_KEYS)
    original = chain.market_block
    chain.market_block = lambda _day, _prices: (market, prod_run.close)
    try:
        record = await chain.run_crowd_day(args.symbol, day, store, population_id=args.population,
                                           narrate=False, concurrency=args.concurrency)
    finally:
        chain.market_block = original
    if record is None or not store.runs:
        return None
    trial = {d.persona_code: d for d in store.runs[-1][1]}
    rows = []
    for prod in sorted(prod_days, key=lambda d: d.persona_code):
        mine = trial.get(prod.persona_code)
        if mine is None:
            continue
        rows.append({
            "code": prod.persona_code, "archetype": prod.archetype, "round": mine.round,
            "same_input": bool(prod.input_hash) and prod.input_hash == mine.input_hash,
            "production": _side(prod), "trial": _side(mine),
        })
    both = [r for r in rows if _asked(r["production"]) and _asked(r["trial"])]
    return {
        "rows": rows,
        "production": {**_summary(rows, "production"), "verdict": prod_run.verdict, "run_cost_usd": prod_run.cost_usd,
                       "belief_balance": prod_run.belief_balance, "net_flow_usd": prod_run.net_flow_usd},
        "trial": {**_summary(rows, "trial"), "verdict": record.verdict, "run_cost_usd": record.cost_usd,
                  "belief_balance": record.belief_balance, "net_flow_usd": record.net_flow_usd,
                  "warnings": record.warnings},
        "asked_on_both": len(both),
        "same_input": sum(1 for r in both if r["same_input"]),
        "same_action": sum(1 for r in both if r["production"]["action"] == r["trial"]["action"]),
        "same_read": sum(1 for r in both if r["production"]["read"] == r["trial"]["read"]),
    }


async def _analysts(inner: DataStore, args, day: date, prod_run, prod_days: list[PersonaDayRecord]) -> list[dict]:
    papers = await inner.fetch_newspapers(args.symbol, day, day)
    digest = digest_or_none(papers[-1] if papers else None)
    earlier = await inner.fetch_crowd_runs(args.population, args.symbol, day - timedelta(days=400), day - timedelta(days=1))
    previous = earlier[-1] if earlier else None
    stored = dict(prod_run.payload.get("narrative") or {})
    notes = [{"model": f"production:{stored.get('model', '')}", "stored": True, "cost_usd": None, **stored}]
    for key in [k for k in args.analyst_models.split(",") if k.strip()]:
        svc = CrowdAnalystService(AI_SETTINGS.analyst_config(key.strip()))
        started = time.monotonic()
        narrative, cost = await chain.narrate_day(prod_run, prod_days, digest, previous, service=svc)
        usage = svc.config.service.get_last_usage() or {}
        notes.append({"model": key.strip(), "stored": False, "cost_usd": cost,
                      "latency_s": round(time.monotonic() - started, 2),
                      "tokens_in": usage.get("input_tokens"), "tokens_out": usage.get("output_tokens"),
                      **narrative.model_dump(exclude={"model"})})
    return notes


def _markdown(days: list[dict], args) -> str:
    who = f"the {args.swap_provider} people on" if args.swap_provider else "persona model"
    lines = [f"# Model trial · {args.population} · {who} `{args.persona_model}` (effort {args.effort})", ""]
    for d in days:
        lines.append(f"## {d['date']}")
        crowd = d.get("crowd")
        if crowd:
            p, t = crowd["production"], crowd["trial"]
            lines += [
                "| | production | trial |", "|---|---|---|",
                f"| verdict | {p['verdict']} | {t['verdict']} |",
                f"| heads B/S/H | {p['buy']}/{p['sell']}/{p['hold']} | {t['buy']}/{t['sell']}/{t['hold']} |",
                f"| asked · failed · ungrounded | {p['asked']} · {p['fallback']} · {p['ungrounded']} | {t['asked']} · {t['fallback']} · {t['ungrounded']} |",
                f"| belief balance | {p['belief_balance']} | {t['belief_balance']} |",
                f"| cohorts unanimous (asked people) | {p['cohorts_unanimous']} | {t['cohorts_unanimous']} |",
                f"| tokens in / out (persona calls) | {p['tokens_in']:,} / {p['tokens_out']:,} | {t['tokens_in']:,} / {t['tokens_out']:,} |",
                f"| persona cost · run cost (USD) | {p['persona_cost_usd']:.4f} · {p['run_cost_usd']:.4f} | {t['persona_cost_usd']:.4f} · {t['run_cost_usd']:.4f} |",
                f"| mean latency (s) | {p['mean_latency_s']} | {t['mean_latency_s']} |",
                "",
                f"Asked on both sides: {crowd['asked_on_both']} · same input {crowd['same_input']} · "
                f"same action {crowd['same_action']} · same read {crowd['same_read']}",
                "",
            ]
            if t["warnings"]:
                lines += [f"Trial warnings: {'; '.join(t['warnings'])}", ""]
        for note in d.get("analysts", []):
            cost = "stored" if note["stored"] else f"${note['cost_usd']:.4f} · {note.get('latency_s')}s · {note.get('tokens_in')} in / {note.get('tokens_out')} out"
            lines.append(f"### Analyst · {note['model']} ({cost})")
            if note.get("is_fallback"):
                lines += [f"Fallback: {note.get('fallback_reason')}", ""]
                continue
            for field in ("crowd_read", "market_maker_read", "game_theory_read", "what_changed"):
                lines.append(f"- **{field}**: {note.get(field, '')}")
            lines += [f"- **watch_tomorrow**: {' / '.join(note.get('watch_tomorrow') or [])}", ""]
    return "\n".join(lines)


async def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--population", default=DEFAULT_POPULATION_ID)
    parser.add_argument("--symbol", default="BTCUSDT")
    parser.add_argument("--from", dest="start", type=_parse_date, required=True)
    parser.add_argument("--to", dest="end", type=_parse_date, required=True)
    parser.add_argument("--persona-model", default=f"anthropic:{ClaudeModelEnums.HAIKU_5_5}",
                        help="provider:model for every person")
    parser.add_argument("--effort", default="low", help="effort for every person's calls")
    parser.add_argument("--swap-provider", default=None,
                        help="only move the people on this provider (e.g. groq); the rest keep their model")
    parser.add_argument("--no-crowd", action="store_true", help="only run the analysts")
    parser.add_argument("--analyst-models",
                        default=f"anthropic:{ClaudeModelEnums.HAIKU_5_5},anthropic:{ClaudeModelEnums.SONNET_5_5}",
                        help="comma-separated provider:model list; empty = no analyst calls")
    parser.add_argument("--concurrency", type=int, default=None, help="persona calls in flight (rate limits)")
    parser.add_argument("--out", default="model-trial")
    args = parser.parse_args(argv)

    inner = DataStore()
    await inner.initialize()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    all_days: list[dict] = []
    spent = 0.0
    day = args.start
    while day <= args.end:
        runs = await inner.fetch_crowd_runs(args.population, args.symbol, day, day)
        live = [r for r in runs if r.mode == "live"] or runs
        if not live:
            print(f"{day}: no stored run")
            day += timedelta(days=1)
            continue
        if not args.no_crowd and run_mode(day) == "live":
            # The day that just closed replays as `live`: the chain would search the web
            # instead of reading production's stored searches. Tomorrow it is a replay.
            print(f"{day}: still the live day, skipped (a trial run would search live)")
            day += timedelta(days=1)
            continue
        prod_run = live[-1]
        prod_days = [d for d in await inner.fetch_population_days(args.population, args.symbol)
                     if d.simulation_date == day and d.run_id == prod_run.run_id]
        entry: dict = {"date": day.isoformat(), "production_run_id": str(prod_run.run_id)}
        if not args.no_crowd:
            entry["crowd"] = await _crowd(inner, args, day, prod_run, prod_days)
            if entry["crowd"]:
                spent += entry["crowd"]["trial"]["run_cost_usd"]
                c = entry["crowd"]
                print(f"{day} verdict {c['production']['verdict']} -> {c['trial']['verdict']} · "
                      f"asked {c['trial']['asked']} failed {c['trial']['fallback']} ungrounded {c['trial']['ungrounded']} · "
                      f"same action {c['same_action']}/{c['asked_on_both']} · trial run ${c['trial']['run_cost_usd']:.4f}")
        entry["analysts"] = await _analysts(inner, args, day, prod_run, prod_days)
        spent += sum(n["cost_usd"] or 0.0 for n in entry["analysts"])
        (out / f"{day.isoformat()}.json").write_text(json.dumps(entry, indent=2, ensure_ascii=False, default=str),
                                                     encoding="utf-8")
        all_days.append(entry)
        day += timedelta(days=1)

    summary = _markdown(all_days, args)
    (out / "summary.md").write_text(summary, encoding="utf-8")
    print(summary)
    print(f"\nestimated spend ${spent:.4f} · nothing stored · files in {out}/")
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main(sys.argv[1:])))
