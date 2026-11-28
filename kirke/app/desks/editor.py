"""The editor and checker: one Haiku agent that reads the whole draft against the fact pool.

It finds repetition across sections, contradictions, numbers that are not in the findings or differ
from them, missing citations, sections off their brief, advice-like tone and length outside the
tier. It never rewrites: the main agent decides, and ``rewrite_section`` sends notes to a writer.
"""
from __future__ import annotations

import json
from functools import lru_cache
from typing import Any

from pydantic_ai import Agent
from pydantic_ai.usage import UsageLimits

from app.config.settings import settings
from app.desks.pool import pool_text
from app.documents.types import EditorNotes, Section, SectionBrief
from app.infra.llm.models import build_model, haiku_settings, run_totals
from app.infra.tracing import trace
from app.prompts import prompt, skill_text
from app.runs.state import RunState


@lru_cache
def editor_agent() -> Agent[RunState, EditorNotes]:
    return Agent(build_model(settings.editor_model), deps_type=RunState, output_type=EditorNotes,
                 instructions=prompt("editor") + "\n\n# The research-craft skill\n\n" + skill_text("research-craft"),
                 name="editor", retries=2, model_settings=haiku_settings(12_000))


def words(sections: list[Section]) -> int:
    return sum(len(p.split()) for s in sections for p in s.paragraphs)


async def review(state: RunState, *, tier: str, title: str, dek: str, sections: list[Section],
                 outline: list[SectionBrief], length: tuple[int, int]) -> EditorNotes | dict[str, Any]:
    draft = {"tier": tier, "title": title, "dek": dek, "sections": [s.model_dump(mode="json") for s in sections]}
    task = "\n\n".join([
        f"The tier is {tier}; its length is {length[0]} to {length[1]} words; the draft has {words(sections)}.",
        "The outline the sections were written from:\n" + json.dumps([b.model_dump(mode="json") for b in outline], ensure_ascii=False),
        "The draft:\n" + json.dumps(draft, ensure_ascii=False, indent=1),
        "The charts placed in it (check that each title is a claim the fact pool supports and each reading line "
        "matches the chart):\n" + "\n".join(f"- {c.id} ({c.kind}): title \"{c.title}\"; reading \"{c.reading}\""
                                              for c in state.charts.values()),
        "The fact pool (the only figures the draft may print, with their evidence ids):\n" + pool_text(state),
        "Return your EditorNotes."])
    async with trace("editor", run_type="agent", inputs={"tier": tier, "sections": [s.id for s in sections]}) as span:
        try:
            result = await editor_agent().run(task, deps=state, usage_limits=UsageLimits(request_limit=settings.editor_request_limit))
        except Exception as exc:  # noqa: BLE001
            span.set(outputs={"ok": False, "error": f"{type(exc).__name__}: {exc}"})
            return {"ok": False, "error": f"{type(exc).__name__}: {exc}"}
        usd = state.cost.add_run("editor", settings.editor_model, result.usage)
        span.add_metadata(run_totals(settings.editor_model, result.usage, usd))
        span.set(outputs=result.output.model_dump(mode="json"))
        return result.output
