"""The main agent: Sonnet 5.5, Kirke's editor in chief. It decides, briefs, reads and edits.

    main agent (Sonnet)     agents/lead/: instructions.md, agent.yaml (tools assess, ask_desks; nine skills on demand)
    ├ skills                skills/*/SKILL.md as deferred capabilities (app/agents/skills.py)
    │  ├ charts             opens draw_chart
    │  ├ mail               opens prepare_mail
    │  └ writing (bundle)   opens write_sections, rewrite_section, edit
    ├ desks (Haiku)         app/agents/desks/run.py, run in parallel by ask_desks
    ├ writers (Haiku)       app/agents/writing/writer.py, run in parallel by write_sections
    └ editor (Haiku)        app/agents/writing/editor.py, run by edit

It returns a LeadOutput; its guard (app/agents/guards/lead.py) holds every citation, chart id and
section id to the run and the size's hard limits, and sends the agent back with the problems when
they fail. The page, the PDF, R2 and the owner's mail are code that runs after it
(app/workflows/agentic/common.py).
"""
from __future__ import annotations

from pydantic_ai import Agent

from app.agents.guards.lead import check_output
from app.agents.lead.types import LeadOutput, assemble
from app.agents.registry import build_agent, model_key, usage_limits
from app.documents.types import Publication
from app.infra.llm.models import run_totals
from app.infra.tracing import trace
from app.runtime.state import RunState

NAME = "lead"


def lead_agent() -> Agent[RunState, LeadOutput]:
    return build_agent(NAME)


async def run_lead(state: RunState, task: str) -> tuple[LeadOutput, Publication]:
    """One run of the main agent within its limits; its cost joins the run's bill."""
    key = model_key(NAME)
    async with trace("lead", run_type="agent", inputs={"task": task}) as span:
        result = await lead_agent().run(task, deps=state, usage_limits=usage_limits(NAME))
        usd = state.cost.add_run("lead", key, result.usage)
        span.add_metadata(run_totals(key, result.usage, usd))
        span.set(outputs=result.output.model_dump(mode="json"))
    _, soft = check_output(state, result.output)
    state.notes += soft
    publication, _ = assemble(result.output, state.sections)
    return result.output, publication

