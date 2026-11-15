"""Does a draft fit its three pages? Measured, not guessed.

The character limits in ``limits.py`` are the first line of defence. This is the exact one:
the draft is laid out on the real template and each sheet is measured in the browser, so a
long question, a tall chart or a wide word cannot push text off a page unnoticed.
"""
from __future__ import annotations

from desk.pipeline.state import ReportRun
from desk.report.draft import ReportDraft
from desk.report.pdf import overflow
from desk.report.render import render_report
from desk.report.sheet import StoredReport, build_sheet
from desk.shared.clock import utcnow

LINE_PX = 26            # one line of body text on the printed page
_PAGES = {
    "p1": "page 1 (shorten short_answer or the title)",
    "p2": "page 2 (shorten similar_days_note and traces_note; net_flow is the shortest chart)",
    "p3": "page 3 (shorten the news headlines and the falsifiers, or cite fewer different sources)",
}


async def fit_problems(run: ReportRun, draft: ReportDraft) -> list[str]:
    """One instruction per page that is too full; empty when the draft fits."""
    stored = StoredReport(written=draft, classification=run.classification,
                          sheet=build_sheet(run, number=run.report_id, rid="aaaaaa", code="aaaaaaaa", created_at=utcnow()))
    html = render_report(stored, run.log.rows, "https://kirkeai.org/r/aaaaaaaa/000000-aaaaaa")
    return [f"The text does not fit {_PAGES.get(sheet, sheet)}: it is about {max(1, round(over / LINE_PX))} lines too long."
            for sheet, over in (await overflow(html)).items()]
