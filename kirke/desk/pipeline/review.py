"""The seam where a reviewer will be called (pipeline step 9).

No reviewer exists yet. When one does, ``review`` is the single place it is called from: it
takes the finished draft with its evidence and answers pass, repair or hold. Until then every
draft passes, and the only gate after the agent's own validator is the manual approval.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from desk.pipeline.state import ReportRun
from desk.report.draft import ReportDraft


@dataclass
class Review:
    verdict: str = "pass"                     # pass | repair | hold
    notes: list[str] = field(default_factory=list)


async def review(run: ReportRun, draft: ReportDraft) -> Review:
    return Review()
