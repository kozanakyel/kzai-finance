"""Run a golden set through real Kirke Studio turns and score it in Langfuse.

    cd kirke
    python -m evals.studio_golden                                   # every case, Studio's own models (Sonnet + Haiku)
    python -m evals.studio_golden --model deepseek:deepseek-flash   # every Studio agent forced onto one model
    python -m evals.studio_golden --model respan:meta/muse-ember-1.1 --cases g01-btc-200w g06-spx-vs-btc-month

Each case is one fresh Studio conversation and one turn, traced in Langfuse as ``studio turn`` and linked to a
dataset run as a Langfuse experiment (one per model, so the dataset's experiments view compares them side by side). Scores
written once, at run time: route (0 or 1), quality (1-5, Haiku judge), passed = route and quality >= 3; cost and
sourcing (0 or 1) and cost_usd are recorded for information
and seconds.

A forced model replaces every Studio agent's model (Kirke, desks, KZAI, research, extractor) while the budget mode
stays "normal", so every tool stays open: it measures the model, not the after-budget rules (where research and
paid tools are off). The set is read from datasets/golden/; upload it first with datasets/upload_langfuse.py.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, Field
from pydantic_ai import Agent
from pydantic_ai.messages import ModelResponse, ToolCallPart

from app.config.settings import REPO_ROOT, settings

GOLDEN = REPO_ROOT / "datasets" / "golden" / "kirke_studio_golden_v1.yaml"
JUDGE_MODEL = "anthropic:claude-haiku-5-5"
TURN_TIMEOUT_S = 420          # past Studio's own 6-minute turn limit; a hung turn is scored as failed
# A data figure: money, a percentage, a unit (k, m, bn, x, bp) or a decimal. Plain integers (dates, "5 papers",
# "23:00 UTC") are not figures.
FIGURE = re.compile(r"(?:[$€£]\s?-?\d[\d,]*(?:\.\d+)?\s?(?:[kmb]n?|million|billion)?"
                    r"|-?\d[\d,]*(?:\.\d+)?\s?(?:%|bp\b|x\b|[kKmM]\b|bn\b|million|billion)"
                    r"|-?\d+\.\d+)", re.I)
# Kirke's sources: an evidence id (E12), a memory id (M3), a link, a named paper (Author et al., 2023) or a named
# data source.
SOURCES = r"Yahoo|Treg|FRED|Farside|SoSoValue|CoinGlass|Coinglass|Binance|Google Trends|Federal Reserve|CME FedWatch"
CITED = re.compile(SOURCES + r"|\b[EM]\d+\b|https?://|\]\(|\bet al\.|\(\D{2,40},? (?:19|20)\d\d\)|arXiv:?\s?\d{4}\.\d{4,5}")


# ---------- scoring ----------

def route_score(case: dict, called: list[str]) -> tuple[int, str]:
    seen = set(called)
    missing = [group for group in case["expected"]["must_call"] if not seen.intersection(group)]
    banned = [tool for tool in case["expected"].get("must_not_call") or [] if tool in seen]
    notes = []
    if missing:
        notes.append("missing: " + "; ".join("/".join(g) for g in missing))
    if banned:
        notes.append("should not call: " + ", ".join(banned))
    return (0 if notes else 1), ("; ".join(notes) or "ok") + f" | called: {', '.join(called) or 'none'}"


def _figures(paragraph: str) -> list[str]:
    return FIGURE.findall(paragraph)


def sourcing_score(answer: str) -> tuple[int, str]:
    """Each paragraph (or table row) with a figure must carry an evidence id or a link. 80% of them pass the set."""
    blocks = [b for b in re.split(r"\n\s*\n", answer) if b.strip()]       # a paragraph, a list or a table
    with_figures = [b for b in blocks if _figures(b)]
    if not with_figures:
        return 1, "no figures"
    cited = sum(1 for b in with_figures if CITED.search(b))
    share = cited / len(with_figures)
    return (1 if share >= 0.8 else 0), f"{cited}/{len(with_figures)} paragraphs with figures cite an evidence id or a source"


class Verdict(BaseModel):
    score: int = Field(ge=1, le=5, description="1 useless or wrong, 3 acceptable, 5 excellent")
    reason: str = Field(description="One or two sentences.")


JUDGE_INSTRUCTIONS = (
    "You grade one answer from Kirke, a behavioural-finance research assistant, against a rubric. Judge substance: "
    "does the answer do what the question asks, with data its tools fetched, and is its reasoning sound? "
    "Market numbers change every day and runs differ: never mark a figure wrong because you remember or expect "
    "another value, and never lower a score because a figure has no evidence id or citation mark. A chart or file "
    "the answer says it made counts as made. Length and format are not faults unless the rubric asks for them. "
    "If the tools failed and the answer has none of the data the question needs, score 2 at most; if it got part "
    "of it and reasons well from it, it can still score 3. 1 = wrong or useless, 3 = right and useful, 5 = excellent.\n\n")


async def quality_score(case: dict, answer: str) -> tuple[int, str, float]:
    prompt = f"Question: {case['question']}\n\nRubric: {case['rubric']}\n\nAnswer:\n{answer[:12000]}"
    from app.infra.llm.models import build_model
    judge = Agent(build_model(JUDGE_MODEL), output_type=Verdict, instructions=JUDGE_INSTRUCTIONS,
                  model_settings={"max_tokens": 16_000})
    result = await judge.run(prompt)
    usage = result.usage
    usd = (usage.input_tokens * 1.0 + usage.output_tokens * 5.0) / 1e6      # Haiku list price, an estimate
    return result.output.score, result.output.reason, usd


# ---------- one Studio turn ----------

def force_model(key: str | None) -> None:
    """Every Studio agent on ``key`` (the modules hold their own reference to model_for)."""
    if not key:
        return
    from app.studio import budget, history, tools, turn, web
    forced = lambda role_name, mode: key  # noqa: E731
    for module in (budget, history, tools, web):
        module.model_for = forced
    turn.budget_mod.model_for = forced


async def run_turn(question: str, model_key: str | None, run_name: str) -> dict[str, Any]:
    from app.agents.registry import build_agent, usage_limits
    from app.infra.tracing import current_trace_id, flush, trace, trace_attributes
    from app.runtime.state import current_run
    from app.studio.activity import Feed, current_feed
    from app.studio.turn import AGENT, finish, new_conversation, prepare

    conversation_id = await new_conversation(title=f"golden: {question[:60]}")
    feed = Feed(queue=asyncio.Queue())
    current_feed.set(feed)
    with trace_attributes(tags=["studio", "kirke", "golden"],
                          metadata={"conversation_id": str(conversation_id), "golden_run": run_name}):
        async with trace("studio turn", run_type="agent", inputs={"question": question}) as root:
            prepared = await prepare(conversation_id)
            state = prepared.state
            if model_key:
                state.studio["desk_model"] = model_key
            current_run.set(state)
            trace_id = current_trace_id()
            state.studio["trace_id"] = trace_id
            started = datetime.now(timezone.utc)
            error = None
            try:
                result = await asyncio.wait_for(
                    build_agent(AGENT).run(question, message_history=prepared.history, deps=state,
                                           model=prepared.model, usage_limits=usage_limits(AGENT)),
                    timeout=TURN_TIMEOUT_S)
                messages = result.all_messages()[len(prepared.history):]
                answer = result.output if isinstance(result.output, str) else json.dumps(result.output, default=str)
                done = await finish(prepared, messages, result.usage, title=question[:80], activity=feed.summary())
                cost = float(done["cost_usd"])
            except (Exception, asyncio.TimeoutError) as exc:  # noqa: BLE001 - a failed turn is a scored result
                messages, answer, cost, error = [], "", float(state.cost.total_usd), f"{type(exc).__name__}: {exc}"
            seconds = (datetime.now(timezone.utc) - started).total_seconds()
            called = [p.tool_name for m in messages if isinstance(m, ModelResponse) for p in m.parts
                      if isinstance(p, ToolCallPart)]
            root.set({"answer": answer, "cost_usd": cost, "model": prepared.model_key, "tools": called, "error": error})
    return {"trace_id": trace_id, "answer": answer, "cost_usd": cost, "called": called, "seconds": seconds,
            "model": prepared.model_key, "error": error}


# ---------- the experiment ----------

def evaluations(case: dict, out: dict, quality: int, reason: str):
    from langfuse import Evaluation
    route, route_note = route_score(case, out["called"])
    cost_ok = 1 if out["cost_usd"] <= case["max_usd"] else 0
    sourcing, sourcing_note = sourcing_score(out["answer"]) if out["answer"] else (0, "no answer")
    passed = int(route and quality >= 3)            # cost and sourcing are recorded, not gating (Ugur, 2026-12-19)
    return [Evaluation(name="route", value=route, comment=route_note),
            Evaluation(name="cost", value=cost_ok, comment=f"${out['cost_usd']:.4f} vs cap ${case['max_usd']}"),
            Evaluation(name="sourcing", value=sourcing, comment=sourcing_note),
            Evaluation(name="quality", value=quality, comment=reason),
            Evaluation(name="passed", value=passed),
            Evaluation(name="cost_usd", value=round(out["cost_usd"], 4)),
            Evaluation(name="seconds", value=round(out["seconds"], 1))]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--set", default=str(GOLDEN))
    parser.add_argument("--model", default=None, help="provider:model for every Studio agent; default: Studio's roles")
    parser.add_argument("--cases", nargs="*", default=None, help="case ids; default: all")
    parser.add_argument("--run-name", default=None)
    parser.add_argument("--out", default=None, help="write the results as JSON here")
    parser.add_argument("--concurrency", type=int, default=10, help="cases run at once (default: all ten)")
    args = parser.parse_args()

    spec = yaml.safe_load(Path(args.set).read_text(encoding="utf-8"))
    cases = {c["id"]: c for c in spec["cases"] if not args.cases or c["id"] in args.cases}
    label = args.model or "sonnet+haiku (studio roles)"
    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M")
    run_name = args.run_name or f"{label} {stamp}"

    from app.infra.tracing import _client, flush, instrument_agents
    client = _client()
    if client is None:
        sys.exit("Langfuse is not configured (KIRKE_LANGFUSE_PUBLIC_KEY / KIRKE_LANGFUSE_SECRET_KEY)")
    instrument_agents()
    force_model(args.model)
    dataset = client.get_dataset(spec["name"])
    items = [i for i in dataset.items if (i.metadata or {}).get("case_id") in cases]
    rows: list[dict] = []

    async def task(*, item, **_):
        case = cases[item.metadata["case_id"]]
        print(f"[{case['id']}] {case['question']}", flush=True)
        out = await run_turn(case["question"], args.model, run_name)
        if out["answer"]:
            quality, reason, judge_usd = await quality_score(case, out["answer"])
        else:
            quality, reason, judge_usd = 1, f"no answer: {out['error']}", 0.0
        out.update(case=case["id"], quality=quality, reason=reason, judge_usd=judge_usd)
        rows.append(out)
        evals = {e.name: e.value for e in evaluations(case, out, quality, reason)}
        print(f"   passed={evals['passed']} route={evals['route']} cost=${out['cost_usd']:.3f} ({evals['cost']}) "
              f"sourcing={evals['sourcing']} quality={quality} {out['seconds']:.0f}s {out['error'] or ''}", flush=True)
        return {k: out[k] for k in ("answer", "called", "cost_usd", "seconds", "model", "error")}

    def evaluator(*, input, output, expected_output, metadata, **_):
        case = cases[metadata["case_id"]]
        row = next(r for r in rows if r["case"] == case["id"])
        return evaluations(case, output, row["quality"], row["reason"])

    result = client.run_experiment(name="kirke-studio-golden", run_name=run_name, data=items,
                                    description=f"Kirke Studio golden set v{spec.get('version')}, model: {label}",
                                    task=task, evaluators=[evaluator], max_concurrency=args.concurrency,
                                    metadata={"model": label})
    flush()
    client.flush()
    print(f"\n{run_name}: {sum(1 for r in rows if evaluations(cases[r['case']], r, r['quality'], '')[4].value)}/{len(rows)} "
          f"passed, quality avg {sum(r['quality'] for r in rows) / max(1, len(rows)):.2f}, "
          f"${sum(r['cost_usd'] for r in rows):.3f} (+ judge ${sum(r['judge_usd'] for r in rows):.3f}), "
          f"experiment {getattr(result, 'experiment_id', None)}")
    if args.out:
        Path(args.out).write_text(json.dumps({"run_name": run_name, "model": label, "rows": rows}, indent=2,
                                             default=str), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
