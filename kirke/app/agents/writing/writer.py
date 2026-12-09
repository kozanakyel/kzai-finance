"""A section writer: one Haiku agent per section, all working from the same fact pool.

The writer (agents/writer/) receives the thesis, the whole outline (so it knows its neighbours and
does not repeat them), its own brief, the fact pool and, when rewriting, its previous text with the
editor's notes (app/agents/briefs/writer.py). It sets its own heading, may draw up to two charts with
``draw_chart`` and returns a Section whose every figure cites an evidence id of this run
(app/agents/guards/writer.py).
"""
from __future__ import annotations

from typing import Any

from pydantic_ai import Agent
from pydantic_ai.exceptions import UsageLimitExceeded

from app.agents.briefs.writer import task_text
from app.agents.registry import build_agent, model_key, usage_limits
from app.documents.types import Section, SectionBrief
from app.infra.llm.models import run_totals
from app.infra.tracing import trace
from app.runtime.state import RunState

NAME = "writer"


def writer_agent() -> Agent[RunState, Section]:
    return build_agent(NAME)


async def write_section(state: RunState, thesis: str, outline: list[SectionBrief], brief: SectionBrief, *,
                        previous: Section | None = None, notes: str | None = None) -> Section | dict[str, Any]:
    limits = usage_limits(NAME, tool_calls=len(brief.charts) + 2)
    async with trace(f"writer:{brief.id}", run_type="agent", inputs={"brief": brief.model_dump(mode="json"),
                                                                     "rewrite": previous is not None}) as span:
        try:
            result = await writer_agent().run(task_text(state, thesis, outline, brief, previous, notes), deps=state,
                                              usage_limits=limits)
        except UsageLimitExceeded as exc:
            span.set(outputs={"ok": False, "error": str(exc)})
            return {"ok": False, "section": brief.id, "error": f"the writer ran past its limits: {exc}"}
        except Exception as exc:  # noqa: BLE001
            span.set(outputs={"ok": False, "error": f"{type(exc).__name__}: {exc}"})
            return {"ok": False, "section": brief.id, "error": f"{type(exc).__name__}: {exc}"}
        key = model_key(NAME)
        usd = state.cost.add_run(f"writer:{brief.id}", key, result.usage)
        span.add_metadata(run_totals(key, result.usage, usd))
        section = result.output.model_copy(update={"id": brief.id, "side": brief.side if result.output.side == "both" else result.output.side})
        span.set(outputs=section.model_dump(mode="json"))
        return section
