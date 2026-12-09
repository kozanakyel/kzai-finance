"""A desk's output check: every finding cites evidence its own tools filed in this run."""
from __future__ import annotations

from typing import Any

from pydantic_ai import ModelRetry, RunContext

from app.agents.desks.types import DeskReport
from app.runtime.state import RunState


def unknown_citations(state: RunState, report: DeskReport) -> list[str]:
    return [f"finding {i} cites {e}" for i, f in enumerate(report.findings, 1) for e in f.evidence if not state.log.has(e)]


def cites_its_own_rows(agent: Any, ctx: RunContext[RunState], report: DeskReport) -> DeskReport:
    """The guard of every agents/desks/*/agent.yaml. The desk's name is its folder's name."""
    desk = agent.folder.name
    bad = unknown_citations(ctx.deps, report)
    if bad:
        raise ModelRetry("Every evidence id must come from a tool result of this run. Fix or drop these findings: "
                         + "; ".join(bad))
    if report.desk != desk:
        report = report.model_copy(update={"desk": desk})
    return report
