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
import time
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
TURN_TIMEOUT_S = 300          # Studio has no turn time limit yet; a hung turn is scored as failed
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
    flush()
    return {"trace_id": trace_id, "answer": answer, "cost_usd": cost, "called": called, "seconds": seconds,
            "model": prepared.model_key, "error": error}


# ---------- Langfuse ----------

class Langfuse:
    def __init__(self) -> None:
        self.http = httpx.Client(base_url=settings.langfuse_base_url.rstrip("/"), timeout=30,
                                 auth=(settings.langfuse_public_key, settings.langfuse_secret_key))

    def _call(self, method: str, url: str, **kwargs) -> httpx.Response:
        """Langfuse Cloud rate-limits the public API: wait and retry on 429."""
        for attempt in range(6):
            r = self.http.request(method, url, **kwargs)
            if r.status_code != 429:
                r.raise_for_status()
                return r
            time.sleep(float(r.headers.get("retry-after") or 2 ** attempt))
        r.raise_for_status()
        return r

    def link(self, dataset: str, case_id: str, trace_id: str, run_name: str, description: str, meta: dict) -> None:
        r = self._call("POST", "/api/public/dataset-run-items", json={
            "runName": run_name, "runDescription": description, "metadata": meta,
            "datasetItemId": f"{dataset}-{case_id}", "traceId": trace_id})
        r.raise_for_status()

    def score(self, trace_id: str, name: str, value: float, comment: str | None = None) -> None:
        """One score per trace and name: the id is fixed, so a second write replaces the first."""
        r = self._call("POST", "/api/public/scores", json={"id": f"{trace_id}-{name}", "traceId": trace_id, "name": name,
                                                       "value": value, "dataType": "NUMERIC", "comment": comment})
        r.raise_for_status()

    def drop_scores(self, trace_id: str, names: tuple[str, ...]) -> None:
        r = self._call("GET", "/api/public/v3/scores", params={"traceId": trace_id, "limit": 100})
        r.raise_for_status()
        for row in r.json().get("data", []):
            if row.get("traceId", trace_id) == trace_id and row.get("name") in names and row.get("id") != f"{trace_id}-{row.get('name')}":
                self._call("DELETE", f"/api/public/scores/{row['id']}")


# ---------- the set ----------

async def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--set", default=str(GOLDEN))
    parser.add_argument("--model", default=None, help="provider:model for every Studio agent; default: Studio's roles")
    parser.add_argument("--cases", nargs="*", default=None, help="case ids; default: all")
    parser.add_argument("--run-name", default=None)
    parser.add_argument("--out", default=None, help="write the results as JSON here")
    parser.add_argument("--rescore", default=None, help="a results JSON: score its saved answers again (no model runs)")
    args = parser.parse_args()
    if args.rescore:
        return rescore(Path(args.rescore), args.set)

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


def rescore(path: Path, set_path: str) -> int:
    """Recompute route, cost, sourcing and passed from a results file (the judge's quality is kept)."""
    data = json.loads(path.read_text(encoding="utf-8"))
    cases = {c["id"]: c for c in yaml.safe_load(Path(set_path).read_text(encoding="utf-8"))["cases"]}
    lf = Langfuse()
    for row in data["rows"]:
        case = cases[row["case"]]
        row["route"], row["notes"]["route"] = route_score(case, row["called"])
        row["cost_ok"] = 1 if row["cost_usd"] <= case["max_usd"] else 0
        row["sourcing"], row["notes"]["sourcing"] = sourcing_score(row["answer"]) if row["answer"] else (0, "no answer")
        row["passed"] = int(row["route"] and row["cost_ok"] and row["sourcing"] and row["quality"] >= 3)
        if row["trace_id"]:
            lf.drop_scores(row["trace_id"], ("route", "cost", "sourcing", "quality", "passed", "cost_usd"))
            lf.score(row["trace_id"], "route", row["route"], row["notes"]["route"])
            lf.score(row["trace_id"], "cost", row["cost_ok"], f"${row['cost_usd']:.4f} vs cap ${case['max_usd']}")
            lf.score(row["trace_id"], "sourcing", row["sourcing"], row["notes"]["sourcing"])
            lf.score(row["trace_id"], "quality", row["quality"], row["notes"]["quality"])
            lf.score(row["trace_id"], "passed", row["passed"])
            lf.score(row["trace_id"], "cost_usd", round(row["cost_usd"], 4))
        print(f"{row['case']}: pass={row['passed']} route={row['route']} cost_ok={row['cost_ok']} "
              f"sourcing={row['sourcing']} quality={row['quality']}")
    path.write_text(json.dumps(data, indent=2, default=str), encoding="utf-8")
    print(f"{data['run_name']}: {sum(r['passed'] for r in data['rows'])}/{len(data['rows'])} passed")
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
