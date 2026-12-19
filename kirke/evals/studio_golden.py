"""Run a golden set through real Kirke Studio turns and score it in Langfuse.

    cd kirke
    python -m evals.studio_golden                                   # every case, Studio's own models (Sonnet + Haiku)
    python -m evals.studio_golden --model deepseek:deepseek-flash   # every Studio agent forced onto one model
    python -m evals.studio_golden --model respan:meta/muse-ember-1.1 --cases g01-btc-200w g06-spx-vs-btc-month

Each case is one fresh Studio conversation and one turn, traced in Langfuse as ``studio turn`` and linked to a
dataset run (one run per model, so Langfuse's dataset view compares them side by side). Scores written on the
trace: route, cost, sourcing (0 or 1), quality (1-5, Haiku judge), passed (0 or 1) and cost_usd.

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

import httpx
import yaml
from pydantic import BaseModel, Field
from pydantic_ai import Agent
from pydantic_ai.messages import ModelResponse, ToolCallPart

from app.config.settings import REPO_ROOT, settings

GOLDEN = REPO_ROOT / "datasets" / "golden" / "kirke_studio_golden_v1.yaml"
JUDGE_MODEL = "anthropic:claude-haiku-5-5"
NUMBER = re.compile(r"(?<![\w.])[-+$]?\d[\d,]*(?:\.\d+)?\s?(?:%|k|K|M|bn|B|x)?")
CITED = re.compile(r"\bE\d+\b|https?://|\[[^\]]*\]\(")
YEARLIKE = re.compile(r"^(19|20)\d\d$")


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
    out = []
    for match in NUMBER.findall(paragraph):
        bare = match.strip().lstrip("$+-").rstrip("%kKMBbnx ").replace(",", "")
        if not bare or YEARLIKE.match(bare) or (bare.isdigit() and len(bare) == 1):
            continue                                    # years and single digits ("3 desks") are not figures
        out.append(match)
    return out


def sourcing_score(answer: str) -> tuple[int, str]:
    """Each paragraph (or table row) with a figure must carry an evidence id or a link. 80% of them pass the set."""
    blocks = [b for b in re.split(r"\n\s*\n|\n(?=\|)", answer) if b.strip()]
    with_figures = [b for b in blocks if _figures(b)]
    if not with_figures:
        return 1, "no figures"
    cited = sum(1 for b in with_figures if CITED.search(b))
    share = cited / len(with_figures)
    return (1 if share >= 0.8 else 0), f"{cited}/{len(with_figures)} paragraphs with figures cite E-ids or links"


class Verdict(BaseModel):
    score: int = Field(ge=1, le=5, description="1 useless or wrong, 3 acceptable, 5 excellent")
    reason: str = Field(description="One or two sentences.")


JUDGE_INSTRUCTIONS = (
    "You grade one answer from Kirke, a behavioural-finance research assistant, against a rubric. "
    "Market numbers change daily: do not mark a figure wrong because you remember another value; judge whether "
    "the answer does what the rubric asks, is specific and sourced, and is honest about what it could not get. "
    "A chart or file the answer says it made counts as made. Score 1-5.")


async def quality_score(case: dict, answer: str) -> tuple[int, str, float]:
    prompt = f"Question: {case['question']}\n\nRubric: {case['rubric']}\n\nAnswer:\n{answer[:12000]}"
    from app.infra.llm.models import build_model
    judge = Agent(build_model(JUDGE_MODEL), output_type=Verdict, instructions=JUDGE_INSTRUCTIONS)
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
    with trace_attributes(session_id=f"kirke-golden-{run_name}", tags=["studio", "kirke", "golden"],
                          metadata={"conversation_id": conversation_id, "golden_run": run_name}):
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
                result = await build_agent(AGENT).run(question, message_history=prepared.history, deps=state,
                                                      model=prepared.model, usage_limits=usage_limits(AGENT))
                messages = result.all_messages()[len(prepared.history):]
                answer = result.output if isinstance(result.output, str) else json.dumps(result.output, default=str)
                done = await finish(prepared, messages, result.usage, title=question[:80], activity=feed.summary())
                cost = float(done["cost_usd"])
            except Exception as exc:  # noqa: BLE001 - a failed turn is a scored result, not a crash
                messages, answer, cost, error = [], "", float(state.cost.total_usd), f"{type(exc).__name__}: {exc}"
            seconds = (datetime.now(timezone.utc) - started).total_seconds()
            called = [p.tool_name for m in messages if isinstance(m, ModelResponse) for p in m.parts
                      if isinstance(p, ToolCallPart)]
            root.set({"answer": answer, "cost_usd": cost, "model": prepared.model_key, "tools": called, "error": error})
    flush()
    return {"trace_id": trace_id, "answer": answer, "cost_usd": cost, "called": called, "seconds": seconds,
            "model": prepared.model_key, "error": error}


# ---------- Langfuse ----------

class Langfuse:
    def __init__(self) -> None:
        self.http = httpx.Client(base_url=settings.langfuse_base_url.rstrip("/"), timeout=30,
                                 auth=(settings.langfuse_public_key, settings.langfuse_secret_key))

    def link(self, dataset: str, case_id: str, trace_id: str, run_name: str, description: str, meta: dict) -> None:
        r = self.http.post("/api/public/dataset-run-items", json={
            "runName": run_name, "runDescription": description, "metadata": meta,
            "datasetItemId": f"{dataset}-{case_id}", "traceId": trace_id})
        r.raise_for_status()

    def score(self, trace_id: str, name: str, value: float, comment: str | None = None) -> None:
        r = self.http.post("/api/public/scores", json={"traceId": trace_id, "name": name, "value": value,
                                                       "dataType": "NUMERIC", "comment": comment})
        r.raise_for_status()


# ---------- the set ----------

async def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--set", default=str(GOLDEN))
    parser.add_argument("--model", default=None, help="provider:model for every Studio agent; default: Studio's roles")
    parser.add_argument("--cases", nargs="*", default=None, help="case ids; default: all")
    parser.add_argument("--run-name", default=None)
    parser.add_argument("--out", default=None, help="write the results as JSON here")
    args = parser.parse_args()

    spec = yaml.safe_load(Path(args.set).read_text(encoding="utf-8"))
    cases = [c for c in spec["cases"] if not args.cases or c["id"] in args.cases]
    label = args.model or "studio-roles (sonnet+haiku)"
    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M")
    run_name = args.run_name or f"{label} {stamp}"

    from app.infra.tracing import instrument_agents
    instrument_agents()
    force_model(args.model)
    lf = Langfuse()

    rows = []
    for case in cases:
        print(f"[{case['id']}] {case['question']}", flush=True)
        turn = await run_turn(case["question"], args.model, run_name)
        route, route_note = route_score(case, turn["called"])
        cost_ok = 1 if turn["cost_usd"] <= case["max_usd"] else 0
        sourcing, sourcing_note = sourcing_score(turn["answer"]) if turn["answer"] else (0, "no answer")
        if turn["answer"]:
            quality, reason, judge_usd = await quality_score(case, turn["answer"])
        else:
            quality, reason, judge_usd = 1, f"no answer: {turn['error']}", 0.0
        passed = int(route and cost_ok and sourcing and quality >= 3)
        row = {"case": case["id"], **{k: turn[k] for k in ("model", "cost_usd", "seconds", "called", "error", "trace_id")},
               "route": route, "cost_ok": cost_ok, "sourcing": sourcing, "quality": quality, "passed": passed,
               "notes": {"route": route_note, "sourcing": sourcing_note, "quality": reason}, "judge_usd": judge_usd,
               "answer": turn["answer"]}
        rows.append(row)
        if turn["trace_id"]:
            lf.link(spec["name"], case["id"], turn["trace_id"], run_name, f"Studio golden set, model: {label}",
                    {"model": label, "set_version": spec.get("version")})
            lf.score(turn["trace_id"], "route", route, route_note)
            lf.score(turn["trace_id"], "cost", cost_ok, f"${turn['cost_usd']:.4f} vs cap ${case['max_usd']}")
            lf.score(turn["trace_id"], "sourcing", sourcing, sourcing_note)
            lf.score(turn["trace_id"], "quality", quality, reason)
            lf.score(turn["trace_id"], "passed", passed)
            lf.score(turn["trace_id"], "cost_usd", round(turn["cost_usd"], 4))
        print(f"   pass={passed} route={route} cost=${turn['cost_usd']:.3f} ({cost_ok}) sourcing={sourcing} "
              f"quality={quality} {turn['seconds']:.0f}s {turn['error'] or ''}", flush=True)

    total = sum(r["cost_usd"] for r in rows)
    print(f"\n{run_name}: {sum(r['passed'] for r in rows)}/{len(rows)} passed, "
          f"quality avg {sum(r['quality'] for r in rows) / max(1, len(rows)):.2f}, ${total:.3f} "
          f"(+ judge ${sum(r['judge_usd'] for r in rows):.3f})")
    if args.out:
        Path(args.out).write_text(json.dumps({"run_name": run_name, "model": label, "rows": rows}, indent=2,
                                             default=str), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
