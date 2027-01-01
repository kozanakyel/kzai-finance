"""The sceptic: a second agent that tries to explain the week's finding away (agents/sceptic/)."""
from __future__ import annotations

from typing import Any

from app.agents.registry import build_agent, model_key, usage_limits
from app.crowd.brief import context
from app.crowd.record import schema
from app.infra.llm.models import run_totals
from app.infra.tracing import trace
from app.runtime.state import RunState
from app.tools.letter import evidence_text

NAME = "sceptic"


async def attack(state: RunState, finding: str, mechanism: str, evidence: list[str]) -> dict[str, Any]:
    task = (f"The week is {state.window_start} to {state.window_end}; the record ends there.\n\nThe proposed finding: {finding}\n"
            f"{context(state)}\nThe mechanism claimed: {mechanism}\n\nThe evidence it rests on:\n{evidence_text(state, evidence)}\n\n"
            f"The record's tables:\n{schema()}")
    async with trace(NAME, run_type="agent", inputs={"finding": finding, "mechanism": mechanism}) as span:
        result = await build_agent(NAME).run(task, deps=state, usage_limits=usage_limits(NAME))
        key = model_key(NAME)
        usd = state.cost.add_run(NAME, key, result.usage)
        span.add_metadata(run_totals(key, result.usage, usd))
        out = result.output.model_dump(mode="json")
        span.set(outputs=out)
    return out
