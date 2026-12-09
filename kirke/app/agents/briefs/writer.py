"""The task a section writer receives: the thesis, the whole outline, its brief, the fact pool."""
from __future__ import annotations

from app.agents.desks.pool import charts_text, pool_text
from app.documents.types import Section, SectionBrief
from app.runtime.state import RunState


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
