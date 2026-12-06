"""What every run shares: open the row and the state, run the main agent, then the code steps.

    open_run      a runs row (status running) and the RunState; KZAI's days brought up to date
    execute       the main agent, then the piece is saved on the row, the page is rendered,
                  the PDF printed when the tier is printed, the draft stored in R2, and the
                  owner mailed a preview (status draft). A failure is recorded (status failed);
                  the piece stays on the row once it has been written

One Langfuse trace per run, named after it, with the run id as the session: under it the main
agent, every desk, writer and editor run, every tool call, every model request with its tokens,
and the render, print and store steps.
"""
from __future__ import annotations

import re
from datetime import date
from typing import Any

from sqlalchemy import select

from app.config.settings import settings
from app.documents.types import PRINTED_TIERS, Publication
from app.evidence.log import EvidenceLog
from app.infra.db.models import Request, Run
from app.infra.db.session import session
from app.infra.mail.resend import ResendService
from app.infra.storage.base import new_secret, report_storage
from app.infra.tracing import current_trace_id, flush, instrument_agents, trace, trace_attributes
from app.kzai.days import load_days, sync_days
from app.lead.agent import run_lead
from app.prompts import prompt_version
from app.runs.state import RunState, current_run
from app.shared.clock import today, utcnow
from app.shared.logger import get_logger

logger = get_logger("runs")


def plain_text(html: str) -> str:
    text = re.sub(r"<(script|style)[\s\S]*?</\1>", " ", html)
    text = re.sub(r"<br\s*/?>|</p>|</h\d>|</li>|</tr>", "\n", text)
    text = re.sub(r"<[^>]+>", "", text)
    return re.sub(r"\n\s*\n+", "\n\n", re.sub(r"[ \t]+", " ", text)).strip()


async def owner_addresses() -> list[str]:
    from app.intake.questions import digest_recipients

    return await digest_recipients()


async def mail_owner(mail: dict[str, str], tag: str) -> str | None:
    """Send the owner one mail; a missing key or a refused send is logged, never fatal."""
    to = await owner_addresses()
    service = ResendService()
    if not to or not service.configured:
        logger.warning("owner mail not sent (%s): no address or no RESEND_API_KEY", tag)
        return None
    try:
        return await service.send(to=to, subject=mail["subject"], html=mail["html"],
                                  text=mail.get("text") or plain_text(mail["html"]), from_=settings.mail_from, tags={"kind": tag})
    except Exception as exc:  # noqa: BLE001
        logger.warning("owner mail failed (%s): %s", tag, exc)
        return None


async def open_run(kind: str, *, window_start: date, window_end: date, request: Request | None = None,
                   question: str | None = None, guard: dict[str, Any] | None = None, instructions: str | None = None,
                   cost_cap_usd: float | None = None, store=None) -> RunState:
    async with session() as db:
        row = Run(kind=kind, request_id=request.id if request else None, status="running", window_start=window_start,
                  window_end=window_end, secret=new_secret(), prompt_version=prompt_version())
        db.add(row)
        await db.flush()
        run_id = row.id
    state = RunState(run_id=run_id, kind=kind, today=today(), window_start=window_start, window_end=window_end,  # type: ignore[arg-type]
                     log=EvidenceLog(run_id), store=store or report_storage(), question=question, guard=guard,
                     instructions=instructions,
                     cost_cap_usd=cost_cap_usd or (settings.weekly_cost_cap_usd if kind == "weekly" else settings.run_cost_cap_usd))
    try:
        await sync_days()
    except Exception as exc:  # noqa: BLE001 - the stored days still serve
        state.notes.append(f"KZAI days could not be brought up to date: {type(exc).__name__}: {exc}")
    state.days = await load_days()
    return state


async def run_secret(run_id: int) -> str:
    async with session() as db:
        return (await db.get(Run, run_id)).secret


async def execute(state: RunState, task: str, *, code: str | None = None) -> dict[str, Any]:
    """Run the main agent on ``task`` and turn its piece into a stored draft the owner is told about.

    The piece and its draft address are written on the row before any file is uploaded, so a
    storage failure still leaves the text."""
    from app.documents.mail import owner_draft_mail
    from app.documents.pdf import print_pdf
    from app.documents.render import render_page
    from app.documents.store import draft_links, next_issue_number, store_draft

    token = current_run.set(state)
    instrument_agents()
    secret = await run_secret(state.run_id)
    outcome: dict[str, Any] = {"run_id": state.run_id, "kind": state.kind}
    publication: Publication | None = None
    links: dict[str, str] | None = None
    number: int | None = None
    trace_id: str | None = None
    try:
        with trace_attributes(session_id=f"kirke-run-{state.run_id}", tags=[state.kind, "kirke"],
                              metadata={"run_id": state.run_id}):
            async with trace(f"{state.kind} run {state.run_id}", run_type="chain",
                             inputs={"task": task, "window": f"{state.window_start}..{state.window_end}"}) as span:
                trace_id = current_trace_id()
                _, publication = await run_lead(state, task)
                links = draft_links(state, secret, code)
                number = await next_issue_number(state.store) if state.kind == "weekly" else None
                await _keep(state, publication, links, trace_id=trace_id, number=number)
                printed = publication.tier in PRINTED_TIERS
                async with trace("render", run_type="chain") as step:
                    html = render_page(publication, state, number=number, pdf_url=links["pdf_link"] if printed else None)
                    pdf = await print_pdf(html) if printed else None
                    step.set(outputs={"html_bytes": len(html), "pdf_bytes": len(pdf) if pdf else 0, "issue": number})
                async with trace("store", run_type="chain") as step:
                    stored = await store_draft(state, publication, html, pdf, secret=secret, code=code)
                    step.set(outputs=stored)
                outcome.update(status="draft", tier=publication.tier, title=publication.title, stored=stored,
                               cost=state.cost.as_dict(), notes=list(state.notes), trace_id=trace_id)
                await _finish(state, status="draft", publication=publication, stored=stored, trace_id=trace_id, number=number)
                mail = owner_draft_mail(state, publication, stored, number=number)
                if state.kind == "weekly" and (state.mail or {}).get("subject"):
                    mail["subject"] = f"Kirke weekly draft: {state.mail['subject']}"
                await mail_owner(mail, tag=f"{state.kind}-draft")
                span.set(outputs={"status": "draft", "tier": publication.tier, "title": publication.title,
                                  "cost_usd": state.cost.total_usd})
    except Exception as exc:  # noqa: BLE001 - a failed run is recorded and reported, never silent
        logger.exception("run %s failed", state.run_id)
        error = f"{type(exc).__name__}: {exc}"
        outcome.update(status="failed", error=error, cost=state.cost.as_dict(), notes=list(state.notes))
        kept = _page_links(state, publication, links) if publication is not None and links is not None else None
        await _finish(state, status="failed", error=error, publication=publication, stored=kept,
                      trace_id=trace_id, number=number)
        await mail_owner({"subject": f"Kirke: run {state.run_id} ({state.kind}) failed",
                          "html": f"<p>Run {state.run_id} ({state.kind}) failed after spending ${state.cost.total_usd:.2f}.</p>"
                                  f"<p>{error}</p><p>Notes: {'; '.join(state.notes) or 'none'}</p>"}, tag=f"{state.kind}-failed")
    finally:
        current_run.reset(token)
        flush()
    return outcome


def _page_links(state: RunState, publication: Publication, links: dict[str, str]) -> dict[str, str | None]:
    """The draft's address, and its PDF's when this run prints one."""
    printed = state.kind == "weekly" or publication.tier in PRINTED_TIERS
    return {"prefix": links["prefix"], "link": links["link"], "pdf_link": links["pdf_link"] if printed else None}


def _output(state: RunState, publication: Publication, stored: dict[str, Any] | None, number: int | None) -> dict[str, Any]:
    return {"publication": publication.model_dump(mode="json"), "notes": list(state.notes),
            "assessment": state.assessment, "mail": state.mail, "number": number,
            "links": {k: stored.get(k) for k in ("link", "pdf_link")} if stored else None,
            "charts": {cid: c.model_dump(mode="json") for cid, c in state.charts.items()}}


async def _keep(state: RunState, publication: Publication, links: dict[str, str], *,
                trace_id: str | None, number: int | None = None) -> None:
    """Write the piece and its draft address before any file is uploaded.

    The run stays ``running``. ``_finish`` later marks it draft or failed. A storage failure,
    or the process stopping during an upload, still leaves the text on the row."""
    record = _page_links(state, publication, links)
    async with session() as db:
        row = await db.get(Run, state.run_id)
        row.tier = state.tier
        row.title = publication.title
        row.draft_key = record["prefix"]
        row.output = _output(state, publication, record, number)
        if trace_id:
            row.trace_id = trace_id


async def _finish(state: RunState, *, status: str, publication: Publication | None = None,
                  stored: dict[str, Any] | None = None, trace_id: str | None = None, error: str | None = None,
                  number: int | None = None) -> None:
    async with session() as db:
        row = await db.get(Run, state.run_id)
        row.status = status
        row.tier = state.tier
        row.cost = state.cost.as_dict()
        row.finished_at = utcnow()
        row.error = error
        if trace_id:
            row.trace_id = trace_id
        if publication is not None:
            row.title = publication.title
            row.output = _output(state, publication, stored, number)
        if stored and stored.get("prefix"):
            row.draft_key = stored.get("prefix")
        if row.request_id and state.kind == "answer":
            request = await db.get(Request, row.request_id)
            if request is not None:
                request.status = "answered" if status == "draft" else "received"


async def latest_runs(limit: int = 20) -> list[Run]:
    async with session() as db:
        return list((await db.execute(select(Run).order_by(Run.id.desc()).limit(limit))).scalars())
