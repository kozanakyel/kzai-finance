"""The fact pool: every desk's findings, shared word for word by the writers and the editor.

One pool keeps a Haiku writer from inventing a number its neighbour printed differently: every
section draws on the same findings with the same evidence ids.
"""
from __future__ import annotations

import json
from typing import Iterable

from app.agents.desks.types import DeskReport
from app.runtime.state import RunState


def report_text(report: DeskReport) -> str:
    lines = [f"## Desk: {report.desk}", f"Reading: {report.reading}"]
    for i, f in enumerate(report.findings, 1):
        extra = "; ".join(x for x in (f"figure {f.figure}" if f.figure else "", f"vs {f.comparison}" if f.comparison else "",
                                      f"as of {f.as_of}", f"weight {f.weight}") if x)
        lines.append(f"{i}. {f.statement} ({extra}) [{', '.join(f.evidence)}]")
    for idea in report.chart_ideas:
        lines.append(f"- chart idea: {idea.chart}: {idea.why}")
    for gap in report.gaps:
        lines.append(f"- gap: {gap}")
    return "\n".join(lines)


def pool_text(state: RunState, desks: Iterable[str] | None = None) -> str:
    """The pool as text; the desks named first when given, then the rest."""
    wanted = list(desks or [])
    order = [d for d in wanted if d in state.fact_pool] + [d for d in state.fact_pool if d not in wanted]
    if not order:
        return "(The fact pool is empty: no desk has reported.)"
    return "\n\n".join(report_text(state.fact_pool[d]) for d in order)


def charts_text(state: RunState) -> str:
    if not state.charts:
        return "(No chart has been drawn yet.)"
    return "\n".join(f"- {c.id}: {c.kind} — \"{c.title}\" (rows {c.evidence})" for c in state.charts.values())


def merge(state: RunState, report: DeskReport) -> None:
    """A second round from the same desk adds to its first report instead of replacing it."""
    old = state.fact_pool.get(report.desk)
    if old is None:
        state.fact_pool[report.desk] = report
        return
    state.fact_pool[report.desk] = DeskReport(
        desk=report.desk, reading=f"{old.reading} {report.reading}".strip(),
        findings=[*old.findings, *report.findings], chart_ideas=[*old.chart_ideas, *report.chart_ideas][:4],
        gaps=[*old.gaps, *report.gaps])


def as_json(state: RunState) -> str:
    return json.dumps({d: r.model_dump(mode="json") for d, r in state.fact_pool.items()}, ensure_ascii=False)
