"""The seven desks: Haiku agents that read raw data with their own tools and hand back typed findings.

    crowd          KZAI's simulated crowd: the record, the days, the arithmetic
    bitcoin_chain  cost basis, exchange flows, activity, mining
    ethereum       stablecoins on Ethereum, WBTC, gas, ETH/BTC
    flows          spot ETFs, IBIT, the Coinbase premium, total stablecoins
    derivatives    funding, open interest, long/short, options, liquidations
    macro          rates, the dollar, stocks, gold, the calendar
    news           headlines, dated articles, X, Reddit, search interest, Fear and Greed

Every desk also holds the shared market tools (price, candles, indicators). A desk sees only its
brief, never the reader's question; it returns a DeskReport whose every finding cites evidence ids
its own tools filed in this run. Desk runs are traced in Langfuse under the run that asked for them.
"""
from __future__ import annotations

import importlib
from functools import lru_cache
from typing import Any

from pydantic_ai import Agent, ModelRetry, RunContext
from pydantic_ai.exceptions import UsageLimitExceeded
from pydantic_ai.usage import UsageLimits

from app.config.settings import settings
from app.desks.types import DeskBrief, DeskReport
from app.infra.llm.models import build_model, haiku_settings, run_totals
from app.infra.tracing import trace
from app.prompts import prompt, skill_text
from app.runs.state import RunState


def toolsets(desk: str) -> list[Any]:
    return [importlib.import_module("app.tools.market").toolset, importlib.import_module(f"app.tools.{desk}").toolset]


def instructions(desk: str) -> str:
    text = prompt(f"desks/{desk}")
    if desk == "crowd":
        text += "\n\n# The kzai-crowd skill\n\n" + skill_text("kzai-crowd")
    return text


def unknown_citations(state: RunState, report: DeskReport) -> list[str]:
    return [f"finding {i} cites {e}" for i, f in enumerate(report.findings, 1) for e in f.evidence if not state.log.has(e)]


@lru_cache
def desk_agent(desk: str) -> Agent[RunState, DeskReport]:
    agent = Agent(build_model(settings.desk_model), deps_type=RunState, output_type=DeskReport,
                  instructions=instructions(desk), toolsets=toolsets(desk), name=f"desk_{desk}", retries=2,
                  model_settings=haiku_settings())

    @agent.output_validator
    def cites_its_own_rows(ctx: RunContext[RunState], report: DeskReport) -> DeskReport:
        bad = unknown_citations(ctx.deps, report)
        if bad:
            raise ModelRetry("Every evidence id must come from a tool result of this run. Fix or drop these findings: "
                             + "; ".join(bad))
        if report.desk != desk:
            report = report.model_copy(update={"desk": desk})
        return report

    return agent


def brief_text(state: RunState, brief: DeskBrief) -> str:
    lines = [f"Today is {state.today} (UTC).", "", "Your brief:", f"Objective: {brief.objective}", "Questions:",
             *[f"- {q}" for q in brief.questions], f"Window: {brief.window_start} to {brief.window_end}."]
    if brief.boundaries:
        lines.append(f"Do not cover: {brief.boundaries}")
    lines.append(f"Tool calls: at most {brief.max_tool_calls}. Call independent tools together in one turn.")
    lines.append("Return your DeskReport: every finding cites the evidence ids of the tool results it rests on.")
    return "\n".join(lines)


async def run_desk(state: RunState, brief: DeskBrief) -> DeskReport | dict[str, Any]:
    """One desk on one brief. A desk that fails comes back as ``{"ok": False, ...}``; the run goes on."""
    limits = UsageLimits(request_limit=settings.desk_request_limit, tool_calls_limit=brief.max_tool_calls + 3)
    async with trace(f"desk:{brief.desk}", run_type="agent", inputs={"brief": brief.model_dump(mode="json")}) as span:
        try:
            result = await desk_agent(brief.desk).run(brief_text(state, brief), deps=state, usage_limits=limits)
        except UsageLimitExceeded as exc:
            span.set(outputs={"ok": False, "error": str(exc)})
            return {"ok": False, "desk": brief.desk, "error": f"the desk ran past its limits: {exc}"}
        except Exception as exc:  # noqa: BLE001 - the lead goes on without this desk
            span.set(outputs={"ok": False, "error": f"{type(exc).__name__}: {exc}"})
            return {"ok": False, "desk": brief.desk, "error": f"{type(exc).__name__}: {exc}"}
        usd = state.cost.add_run(f"desk:{brief.desk}", settings.desk_model, result.usage)
        span.add_metadata(run_totals(settings.desk_model, result.usage, usd))
        span.set(outputs=result.output.model_dump(mode="json"))
        return result.output
