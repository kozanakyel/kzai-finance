"""The editor and checker: one Haiku agent that reads the whole draft against the fact pool.

It finds repetition across sections, contradictions, numbers that are not in the findings or differ
from them, missing citations, sections off their brief, advice-like tone and length outside the
tier. It never rewrites: the main agent decides, and ``rewrite_section`` sends notes to a writer.
The agent is agents/editor/; its task is app/agents/briefs/editor.py.
"""
from __future__ import annotations

from typing import Any

from pydantic_ai import Agent

from app.agents.briefs.editor import editor_task
from app.agents.registry import build_agent, model_key, usage_limits
from app.documents.types import EditorNotes, Section, SectionBrief
from app.infra.llm.models import run_totals
from app.infra.tracing import trace
from app.runtime.state import RunState

NAME = "editor"


def editor_agent() -> Agent[RunState, EditorNotes]:
    return build_agent(NAME)


async def review(state: RunState, *, tier: str, title: str, dek: str, sections: list[Section],
                 outline: list[SectionBrief], length: tuple[int, int]) -> EditorNotes | dict[str, Any]:
    task = editor_task(state, tier=tier, title=title, dek=dek, sections=sections, outline=outline, length=length)
    async with trace("editor", run_type="agent", inputs={"tier": tier, "sections": [s.id for s in sections]}) as span:
        try:
            result = await editor_agent().run(task, deps=state, usage_limits=usage_limits(NAME))
        except Exception as exc:  # noqa: BLE001
            span.set(outputs={"ok": False, "error": f"{type(exc).__name__}: {exc}"})
            return {"ok": False, "error": f"{type(exc).__name__}: {exc}"}
        key = model_key(NAME)
        usd = state.cost.add_run("editor", key, result.usage)
        span.add_metadata(run_totals(key, result.usage, usd))
        span.set(outputs=result.output.model_dump(mode="json"))
        return result.output
