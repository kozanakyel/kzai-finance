"""The report pipeline, one request at a time. This shell is plain code; no step here is left
to a model, so none of them can be skipped.

     2 queue      take the next due request                       intake/service.py
     3 classify   language, type, in scope; advice -> mirror      agents/classifier.py
       prepare    bring kzai_days up to date, file the calendar   kzai/days.py
     4-8 write    one run of the main agent: plan, collect,       agents/kirke.py
                  compute, chart, write                           pipeline/collect.py
     9 review     the seam for a reviewer (nothing yet)           pipeline/review.py
    10 render     page, PDF, mail summary                         report/, pipeline/deliver.py
    11 deliver    files under the person's folder; dated claims into the ledger;
                  the report waits for approval. Mail is sent only by the send command.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from sqlalchemy import select

from desk.agents.classifier import classify
from desk.agents.kirke import write_report
from desk.agents.prompts import prompt_version
from desk.evidence.log import Datum, EvidenceLog
from desk.infra import tracing
from desk.infra.db.models import Claim, Report, Request, Subscriber
from desk.infra.db.session import session
from desk.infra.llm.models import RunCost
from desk.infra.storage.base import new_rid
from desk.intake.service import due_requests, needs_manual_approval
from desk.kzai.client import kzai_url
from desk.kzai.days import calendar, load_days, sync_days
from desk.pipeline.deliver import Delivered, chart_pngs, redraw_pngs, render_and_store
from desk.pipeline.review import review
from desk.pipeline.state import ReportRun
from desk.report.draft import Classification, ReportDraft
from desk.report.sheet import StoredReport, build_sheet
from desk.shared.clock import today, utcnow
from desk.shared.logger import ascii_safe, get_logger

logger = get_logger("pipeline")


@dataclass
class Outcome:
    request_id: int
    status: str                                # awaiting_approval | approved | rejected | failed
    report_id: int | None = None
    detail: str = ""
    delivered: Delivered | None = None
    cost: dict[str, Any] | None = None


async def open_report(request_id: int) -> tuple[int, str, str, str, str]:
    """Mark the request running and open its report row. Returns the report id, the question,
    the language, the subscriber's folder code and their unsubscribe token."""
    async with session() as db:
        request = await db.get(Request, request_id)
        subscriber = await db.get(Subscriber, request.subscriber_id)
        request.status = "running"
        report = Report(request_id=request.id, status="writing", prompt_version=prompt_version())
        db.add(report)
        await db.flush()
        return report.id, request.question, request.lang, subscriber.code, subscriber.unsub_token


async def prepare(report_id: int, question: str, lang: str, classification: Classification, cost: RunCost) -> ReportRun:
    """Bring the local KZAI days up to date and start the run's state with the calendar filed."""
    async with tracing.trace("prepare") as span:
        synced = await sync_days()
        days = await load_days()
        run = ReportRun(report_id=report_id, question=question, lang=lang, classification=classification, today=today(),
                        log=EvidenceLog(report_id), days=days, cost=cost)
        await run.file("calendar", Datum("KZAI record: calendar", kzai_url("record"), calendar(days)))
        span.set(outputs={"n_days": len(days), "fetched_now": synced["n_fetched"], "last_day": str(synced["last_day"])})
    return run


async def _close(request_id: int, report_id: int, *, request_status: str, report_status: str, **fields: Any) -> None:
    async with session() as db:
        (await db.get(Request, request_id)).status = request_status
        report = await db.get(Report, report_id)
        report.status = report_status
        for name, value in fields.items():
            setattr(report, name, value)


async def finish(run: ReportRun, draft: ReportDraft, *, code: str, unsub_token: str, storage=None) -> tuple[StoredReport, Delivered]:
    """Steps 10 and 11 without the mail: build the stored report, save it, render and file it.
    The row is written first, so a draft is never lost to a printing error."""
    stored = StoredReport(
        written=draft, classification=run.classification, cost=run.cost.as_dict(),
        sheet=build_sheet(run, number=run.report_id, rid=new_rid(), code=code, created_at=utcnow()))
    async with session() as db:
        (await db.get(Report, run.report_id)).draft = stored.model_dump(mode="json")
    delivered = await render_and_store(stored, run.log, prompt_version=prompt_version(), unsub_token=unsub_token,
                                       chart_pngs=chart_pngs(run), storage=storage)
    return stored, delivered


async def run_request(request_id: int) -> Outcome:
    """One request from the queue to a stored report awaiting approval."""
    report_id, question, lang, code, unsub_token = await open_report(request_id)
    cost = RunCost()
    plan: dict[str, Any] = {}
    trace_id = None
    try:
        with tracing.trace_attributes(session_id=f"report {report_id:04d}", tags=["kirke", "report"]):
            async with tracing.trace(f"report {report_id:04d}", inputs={"question": question, "lang": lang}) as root:
                trace_id = tracing.current_trace_id()
                classification = await classify(question, cost)
                plan["classification"] = classification.model_dump()
                if not classification.in_scope:
                    await _close(request_id, report_id, request_status="rejected", report_status="rejected", plan=plan,
                                 trace_id=trace_id)
                    root.set(outputs={"status": "rejected", "reason": classification.out_of_scope_reason})
                    return Outcome(request_id, "rejected", report_id, classification.out_of_scope_reason or "out of scope")

                run = await prepare(report_id, question, lang, classification, cost)
                draft = await write_report(run)
                plan["plan"] = run.plan.model_dump(mode="json") if run.plan else None
                plan["gaps"] = run.gaps
                verdict = await review(run, draft)
                stored, delivered = await finish(run, draft, code=code, unsub_token=unsub_token)
                stored.notes = verdict.notes

                async with session() as db:
                    db.add_all([Claim(report_id=report_id, text=c.text, due_at=c.due_at) for c in draft.claims])
                    status = "awaiting_approval" if await needs_manual_approval(db, report_id) else "approved"
                await _close(request_id, report_id, request_status="done", report_status=status, plan=plan,
                             draft=stored.model_dump(mode="json"), html_path=delivered.html_key,
                             pdf_path=delivered.pdf_key, trace_id=trace_id)
                root.set(outputs={"status": status, "title": draft.title, "cost_usd": cost.total_usd})
                return Outcome(request_id, status, report_id, draft.title, delivered, cost.as_dict())
    except Exception as exc:  # noqa: BLE001 - one failed report must not stop the queue
        logger.exception("report %s failed: %s", report_id, ascii_safe(exc))
        await _close(request_id, report_id, request_status="failed", report_status="failed", plan=plan or None,
                     trace_id=trace_id)
        return Outcome(request_id, "failed", report_id, f"{type(exc).__name__}: {exc}", cost=cost.as_dict())
    finally:
        tracing.flush()


async def work(limit: int | None = None) -> list[Outcome]:
    """Run the queue once: every request whose day has come, oldest first, one at a time."""
    return [await run_request(request_id) for request_id in await due_requests(limit)]


async def rerender(report_id: int) -> Delivered:
    """Print a stored report again from its row and its evidence (same rid, same folder)."""
    async with session() as db:
        report = await db.get(Report, report_id)
        request = await db.get(Request, report.request_id)
        subscriber = await db.get(Subscriber, request.subscriber_id)
        stored = StoredReport.model_validate(report.draft)
        version, token = report.prompt_version, subscriber.unsub_token
    log = await EvidenceLog.load(report_id)
    return await render_and_store(stored, log, prompt_version=version, unsub_token=token,
                                  chart_pngs=await redraw_pngs(stored, log, await load_days()))


async def list_reports() -> list[dict[str, Any]]:
    async with session() as db:
        rows = (await db.execute(select(Report, Request).join(Request).order_by(Report.id))).all()
    return [{"report": report.id, "status": report.status, "lang": request.lang,
             "title": ((report.draft or {}).get("written") or {}).get("title", ""), "pdf": report.pdf_path,
             "question": request.question} for report, request in rows]
