"""Questions left on the site. Nothing is answered by itself.

    form -> kirke-api      receive()            the question and the email are stored as `received`
    kirke-worker           app/workflows/agentic/intake         the guard reads it; the asker gets "we have your question"
    kirke-worker, daily    app/workflows/deterministic/digest   the owner gets one mail with the new questions and emails
    the owner              close()              dealt with (answered by hand, or no reply needed)

Kirke prepares no answer and no report for a question by itself. ``receive`` touches only the database, because the API holds no model or mail key. The guard
and both mails run in the worker. A question is never lost to a failed guard or a failed mail:
it is stored first, and what could not be done is tried again on the next round.
"""
from __future__ import annotations

import re
from datetime import datetime, time, timezone
from typing import Any

from sqlalchemy import func, select

from app.config.settings import settings
from app.infra.db.models import Request, Subscriber
from app.infra.db.session import session
from app.intake.service import LANGUAGES, _has_open_request, _subscriber
from app.shared.clock import today, utcnow
from app.shared.errors import QueueRuleError
from app.shared.logger import get_logger

logger = get_logger("questions")
_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _day_start() -> datetime:
    return datetime.combine(today(), time.min, tzinfo=timezone.utc)


async def receive(email: str, question: str, lang: str, *, weekly_opt_in: bool = False) -> Request:
    """Store a question from the site. Raises ``QueueRuleError`` when a rule says no:
    one open question per email, and ``questions_per_day`` from readers in a day."""
    question, email = question.strip(), email.strip().lower()
    if not question:
        raise QueueRuleError("the question is empty")
    if not _EMAIL.match(email):
        raise QueueRuleError("the email address is not valid")
    if lang not in LANGUAGES:
        raise QueueRuleError(f"questions are taken in {', '.join(LANGUAGES)}; got {lang!r}")
    async with session() as db:
        subscriber = await _subscriber(db, email, lang, "reader", confirmed=False)
        if weekly_opt_in:
            subscriber.weekly_opt_in = True
        if subscriber.role != "owner":
            if await _has_open_request(db, subscriber.id):
                raise QueueRuleError("this email already has an open question")
            taken = await db.scalar(select(func.count()).select_from(Request).join(Subscriber).where(
                Request.queued_at >= _day_start(), Subscriber.role != "owner", Request.status.in_(("received", "closed"))))
            if (taken or 0) >= settings.questions_per_day:
                raise QueueRuleError("the desk has taken its questions for today")
        request = Request(subscriber_id=subscriber.id, question=question, lang=lang, status="received", queued_at=utcnow())
        db.add(request)
        await db.flush()
        return request


async def owner_question(question: str, lang: str = "en") -> int:
    """File a question as the owner's own (from the chat): it waits as ``received`` like any other,
    outside the readers' daily count. The owner is the first subscriber with the owner role, else DIGEST_TO."""
    question = question.strip()
    if not question:
        raise QueueRuleError("the question is empty")
    async with session() as db:
        owner = await db.scalar(select(Subscriber).where(Subscriber.role == "owner").order_by(Subscriber.id).limit(1))
        if owner is None:
            address = next((a.strip() for a in settings.digest_to.split(",") if a.strip()), "")
            if not address:
                raise QueueRuleError("there is no owner: set DIGEST_TO or add a subscriber with the owner role")
            owner = await _subscriber(db, address, lang, "owner")
        request = Request(subscriber_id=owner.id, question=question, lang=lang, status="received", queued_at=utcnow())
        db.add(request)
        await db.flush()
        return request.id


async def open_questions() -> list[dict[str, Any]]:
    """Every question that still waits for a person, oldest first."""
    async with session() as db:
        rows = (await db.execute(select(Request, Subscriber.email).join(Subscriber)
                                 .where(Request.status == "received").order_by(Request.id))).all()
    return [{"id": r.id, "received_at": r.queued_at, "email": email, "lang": r.lang, "question": r.question, "guard": r.guard or {},
             "acknowledged": r.ack_sent_at is not None, "in_digest": r.digested_at is not None} for r, email in rows]


async def _received(db, request_id: int) -> Request:
    request = await db.get(Request, request_id)
    if request is None:
        raise QueueRuleError(f"there is no request {request_id}")
    if request.status != "received":
        raise QueueRuleError(f"request {request_id} is {request.status}, not a question waiting for a person")
    return request


async def close(request_id: int) -> Request:
    """The owner has dealt with a question (answered it by hand, or it needs no reply)."""
    async with session() as db:
        request = await _received(db, request_id)
        request.status = "closed"
        return request


async def unsubscribe(token: str) -> bool:
    """The link under every mail: no weekly letter, and the person's open questions are closed
    so nothing more is sent to them. Returns False for a token nobody has."""
    async with session() as db:
        subscriber = (await db.execute(select(Subscriber).where(Subscriber.unsub_token == token))).scalar_one_or_none()
        if subscriber is None:
            return False
        subscriber.weekly_opt_in = False
        for request in (await db.execute(select(Request).where(Request.subscriber_id == subscriber.id, Request.status == "received"))).scalars():
            request.status = "closed"
        return True
