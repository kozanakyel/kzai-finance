"""A writer's output check: every citation and chart of the section belongs to this run."""
from __future__ import annotations

from typing import Any

from pydantic_ai import ModelRetry, RunContext

from app.documents.types import Section
from app.evidence.log import cited_ids
from app.runtime.state import RunState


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


def holds_to_the_pool(agent: Any, ctx: RunContext[RunState], section: Section) -> Section:
    """The guard of agents/writer/agent.yaml."""
    problems = section_problems(ctx.deps, section)
    if problems:
        raise ModelRetry("Fix these and return the whole section again:\n- " + "\n- ".join(problems))
    return section
