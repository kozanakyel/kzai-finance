"""The weekly letter's agent: it finds the week's finding, has it attacked, draws it and writes it.

    letter (agents/letter/)     query_record, press_headlines, find_papers, read_paper, challenge, draw_picture, draw_flow
    └ sceptic (agents/sceptic/) query_record; run by challenge

Code does the counting and the drawing (app/crowd, app/charts/picture.py) and holds every printed figure, quote and
picture to the run's evidence (app/agents/guards/letter.py).
"""
from __future__ import annotations

from app.agents.guards.letter import soft_notes
from app.agents.letter.types import LetterOutput, assemble
from app.agents.registry import build_agent, model_key, usage_limits
from app.documents.types import Publication
from app.infra.llm.models import run_totals
from app.infra.tracing import trace
from app.runtime.state import RunState

NAME = "letter"


async def run_letter(state: RunState, task: str) -> tuple[LetterOutput, Publication]:
    key = model_key(NAME)
    async with trace(NAME, run_type="agent", inputs={"task": task}) as span:
        result = await build_agent(NAME).run(task, deps=state, usage_limits=usage_limits(NAME))
        usd = state.cost.add_run(NAME, key, result.usage)
        span.add_metadata(run_totals(key, result.usage, usd))
        span.set(outputs=result.output.model_dump(mode="json"))
    output = result.output
    state.assessment = {"shape": output.shape, "finding": output.finding, "behaviour": output.behaviour, "mechanism": output.mechanism, "challenges": state.challenges}
    state.mail = {"subject": output.title, "note": None}
    state.notes += soft_notes(state, output)
    return output, assemble(output)
