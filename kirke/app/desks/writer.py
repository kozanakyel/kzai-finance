"""A section writer: one Haiku agent per section, all working from the same fact pool.

The writer receives the thesis, the whole outline (so it knows its neighbours and does not repeat
them), its own brief, the fact pool and, when rewriting, its previous text with the editor's notes.
It sets its own heading, may draw up to two charts with ``draw_chart`` and returns a Section whose
every figure cites an evidence id of this run.
"""
from __future__ import annotations

from functools import lru_cache
from typing import Any

from pydantic_ai import Agent, ModelRetry, RunContext
from pydantic_ai.exceptions import UsageLimitExceeded
from pydantic_ai.usage import UsageLimits

from app.config.settings import settings
from app.desks.pool import charts_text, pool_text
from app.documents.types import Section, SectionBrief
from app.evidence.log import cited_ids
from app.infra.llm.models import build_model, haiku_settings, run_totals
from app.infra.tracing import trace
from app.prompts import prompt, skill_text
from app.runs.state import RunState
from app.tools.charts import draw_chart


def writer_instructions() -> str:
    return "\n\n".join([prompt("writer"), "# The research-craft skill\n\n" + skill_text("research-craft"),
                        "# The charts skill\n\n" + skill_text("charts")])


def section_problems(state: RunState, section: Section) -> list[str]:
    problems = []
    for i, paragraph in enumerate(section.paragraphs, 1):
        for n in cited_ids(paragraph):
            if not state.log.has(n):
                problems.append(f"paragraph {i} cites E{n}, which is not an evidence id of this run")
    for cid in section.charts:
        if cid not in state.charts:
            problems.append(f"chart {cid} was not drawn in this run; draw it with draw_chart or drop it")
    if len(section.title) > 80:
        problems.append(f"the heading is {len(section.title)} characters; keep it to 80")
    if not any(cited_ids(p) for p in section.paragraphs):
        problems.append("the section cites no evidence; every figure needs its [E..]")
    return problems


@lru_cache
def writer_agent() -> Agent[RunState, Section]:
    agent = Agent(build_model(settings.writer_model), deps_type=RunState, output_type=Section,
                  instructions=writer_instructions(), tools=[draw_chart], name="writer", retries=3,
                  model_settings=haiku_settings(12_000))

    @agent.output_validator
    def holds_to_the_pool(ctx: RunContext[RunState], section: Section) -> Section:
        problems = section_problems(ctx.deps, section)
        if problems:
            raise ModelRetry("Fix these and return the whole section again:\n- " + "\n- ".join(problems))
        return section

    return agent


def outline_text(outline: list[SectionBrief]) -> str:
    return "\n".join(f"- {b.id}: {b.purpose}" + (f" (angle: {b.angle})" if b.angle else "") for b in outline)


def task_text(state: RunState, thesis: str, outline: list[SectionBrief], brief: SectionBrief,
              previous: Section | None = None, notes: str | None = None) -> str:
    parts = [f"Today is {state.today} (UTC). The piece covers {state.window_start} to {state.window_end}.",
             f"The thesis of the whole piece:\n{thesis}",
             f"The whole outline, in reading order (write only your own section; do not repeat your neighbours):\n{outline_text(outline)}",
             "Your section brief:\n" + brief.model_dump_json(indent=2),
             f"Charts already drawn in this run (you may use these ids too):\n{charts_text(state)}",
             f"The fact pool (every desk's findings; use only these figures and cite their evidence ids):\n{pool_text(state, brief.desks)}"]
    if previous is not None:
        parts.append("Your previous text:\n" + previous.model_dump_json(indent=2))
    if notes:
        parts.append(f"The editor's notes to fix now:\n{notes}")
    parts.append(f"Return the Section with id {brief.id!r}.")
    return "\n\n".join(parts)


async def write_section(state: RunState, thesis: str, outline: list[SectionBrief], brief: SectionBrief, *,
                        previous: Section | None = None, notes: str | None = None) -> Section | dict[str, Any]:
    limits = UsageLimits(request_limit=settings.writer_request_limit, tool_calls_limit=len(brief.charts) + 2)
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
        usd = state.cost.add_run(f"writer:{brief.id}", settings.writer_model, result.usage)
        span.add_metadata(run_totals(settings.writer_model, result.usage, usd))
        section = result.output.model_copy(update={"id": brief.id, "side": brief.side if result.output.side == "both" else result.output.side})
        span.set(outputs=section.model_dump(mode="json"))
        return section
