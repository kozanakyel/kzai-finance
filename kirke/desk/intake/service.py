"""Intake and the queue, in plain code: who asks, what waits, what runs next.

Rules (numbers live in settings):
- five reports a day, first come first served; a request gets the first day with a free slot
- one open request per email: a new one is taken only after the last report was sent
- the owner files like everyone else but has no daily cap and no one-open rule
- the first twenty reports wait for a manual approval before they may be sent

A request made from the command line is the operator's own, so it is confirmed and queued at
once. A question left on the site takes another road (``desk/intake/questions.py``): it is
stored as ``received`` and waits for a person; nothing here writes a report for it by itself.
"""
from __future__ import annotations

import secrets
from datetime import date, timedelta

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from desk.config.settings import settings
from desk.infra.db.models import Report, Request, Subscriber
from desk.infra.db.session import session
from desk.infra.storage.base import new_code
from desk.report.draft import LANGUAGES
from desk.shared.clock import today, utcnow
from desk.shared.errors import QueueRuleError

OPEN_REQUEST = ("received", "pending_confirm", "queued", "running")


async def _subscriber(db: AsyncSession, email: str, lang: str, role: str, *, confirmed: bool = True) -> Subscriber:
    email = email.strip().lower()
    subscriber = (await db.execute(select(Subscriber).where(Subscriber.email == email))).scalar_one_or_none()
    if subscriber is None:
        subscriber = Subscriber(code=new_code(), email=email, role=role, lang=lang, confirmed_at=utcnow() if confirmed else None,
                                weekly_opt_in=False, unsub_token=secrets.token_urlsafe(24))
        db.add(subscriber)
        await db.flush()
    elif role == "owner" and subscriber.role != "owner":
        subscriber.role = "owner"
    return subscriber


async def _has_open_request(db: AsyncSession, subscriber_id: int) -> bool:
    waiting = await db.scalar(select(func.count()).select_from(Request).where(
        Request.subscriber_id == subscriber_id, Request.status.in_(OPEN_REQUEST)))
    undelivered = await db.scalar(select(func.count()).select_from(Report).join(Request).where(
        Request.subscriber_id == subscriber_id, Report.status.in_(("writing", "awaiting_approval", "approved"))))
    return bool(waiting or undelivered)


async def next_free_day(db: AsyncSession, start: date) -> date:
    """The first day from ``start`` on with fewer readers' requests than the daily capacity."""
    counts = dict((await db.execute(
        select(Request.scheduled_for, func.count()).join(Subscriber)
        .where(Request.scheduled_for >= start, Subscriber.role != "owner",
               Request.status.in_(("queued", "running", "done")))
        .group_by(Request.scheduled_for))).all())
    day = start
    while counts.get(day, 0) >= settings.reports_per_day:
        day += timedelta(days=1)
    return day


async def ask(email: str, question: str, lang: str, *, owner: bool = False) -> Request:
    """Take a question into the queue. Raises ``QueueRuleError`` when a rule says no."""
    question = question.strip()
    if not question:
        raise QueueRuleError("the question is empty")
    if lang not in LANGUAGES:
        raise QueueRuleError(f"reports are written in {', '.join(LANGUAGES)}; got {lang!r}")
    async with session() as db:
        subscriber = await _subscriber(db, email, lang, "owner" if owner else "reader")
        is_owner = subscriber.role == "owner"
        if not is_owner and await _has_open_request(db, subscriber.id):
            raise QueueRuleError("this email already has an open request; a new one is taken after its report is sent")
        day = today() if is_owner else await next_free_day(db, today())
        request = Request(subscriber_id=subscriber.id, question=question, lang=lang, status="queued",
                          queued_at=utcnow(), scheduled_for=day)
        db.add(request)
        await db.flush()
        return request


async def capacity() -> dict[str, object]:
    """How full today is, and the first day with a free slot."""
    async with session() as db:
        taken = await db.scalar(select(func.count()).select_from(Request).join(Subscriber).where(
            Request.scheduled_for == today(), Subscriber.role != "owner",
            Request.status.in_(("queued", "running", "done"))))
        free = await next_free_day(db, today())
    return {"per_day": settings.reports_per_day, "taken_today": int(taken or 0), "next_free_day": str(free)}


async def due_requests(limit: int | None = None) -> list[int]:
    """Ids of the queued requests whose day has come, oldest first."""
    query = (select(Request.id).where(Request.status == "queued", Request.scheduled_for <= today())
             .order_by(Request.queued_at, Request.id))
    if limit:
        query = query.limit(limit)
    async with session() as db:
        return list((await db.execute(query)).scalars())


async def needs_manual_approval(db: AsyncSession, report_id: int) -> bool:
    """True for the first ``manual_approval_first`` reports the desk finishes."""
    earlier = await db.scalar(select(func.count()).select_from(Report).where(
        Report.id < report_id, Report.status.in_(("awaiting_approval", "approved", "sent"))))
    return (earlier or 0) < settings.manual_approval_first


async def approve(report_id: int) -> Report:
    async with session() as db:
        report = await db.get(Report, report_id)
        if report is None:
            raise QueueRuleError(f"there is no report {report_id}")
        if report.status != "awaiting_approval":
            raise QueueRuleError(f"report {report_id} is {report.status}, not awaiting approval")
        report.status = "approved"
        return report
