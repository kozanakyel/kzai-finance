"""The task a desk receives: its brief, as text. A desk never sees the reader's question."""
from __future__ import annotations

from app.agents.desks.types import DeskBrief
from app.runtime.state import RunState


def brief_text(state: RunState, brief: DeskBrief) -> str:
    lines = [f"Today is {state.today} (UTC).", "", "Your brief:", f"Objective: {brief.objective}", "Questions:",
             *[f"- {q}" for q in brief.questions], f"Window: {brief.window_start} to {brief.window_end}."]
    if brief.boundaries:
        lines.append(f"Do not cover: {brief.boundaries}")
    lines.append(f"Tool calls: at most {brief.max_tool_calls}. Call independent tools together in one turn.")
    lines.append("Return your DeskReport: every finding cites the evidence ids of the tool results it rests on.")
    return "\n".join(lines)
