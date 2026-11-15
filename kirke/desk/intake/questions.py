"""Questions left on the site. Nothing is answered by itself.

    form -> kirke-api      receive()            the question and the email are stored as `received`
    kirke-worker           handle_received()    the guard reads it; the asker gets "we have your question"
    kirke-worker, daily    send_digest_if_due() the owner gets one mail with the new questions and emails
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

from desk.agents.guard import read_question
from desk.config.settings import settings
from desk.infra.db.models import Request, Subscriber
from desk.infra.db.session import session
from desk.infra.mail.resend import ResendService
from desk.intake import mail
from desk.intake.service import _has_open_request, _subscriber
from desk.report.draft import LANGUAGES
from desk.shared.clock import today, utcnow
from desk.shared.errors import QueueRuleError
from desk.shared.logger import get_logger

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


async def handle_received() -> dict[str, int]:
    """One worker round over the stored questions: read the ones the guard has not read, and
    acknowledge the ones not yet acknowledged. Each step is saved as soon as it is done."""
    async with session() as db:
        rows = (await db.execute(
            select(Request.id, Request.question, Request.lang, Request.guard, Request.ack_sent_at, Subscriber.email, Subscriber.unsub_token)
            .join(Subscriber).where(Request.status == "received", (Request.guard.is_(None)) | (Request.ack_sent_at.is_(None)))
            .order_by(Request.id))).all()
    done = {"read": 0, "acknowledged": 0}
    mailer = ResendService()
    for request_id, question, lang, guard, ack_sent_at, email, token in rows:
        if guard is None:
            reading = await read_question(question)
            if reading.get("ok"):                 # a guard that could not answer is tried again next round
                async with session() as db:
                    (await db.get(Request, request_id)).guard = reading
                done["read"] += 1
        if ack_sent_at is None and mailer.configured:
            message = mail.acknowledgement(question, lang, token)
            try:
                await mailer.send(to=[email], subject=message["subject"], html=message["html"], text=message["text"],
                                  from_=settings.mail_from, tags={"kind": "question_received"})
            except Exception as exc:  # noqa: BLE001 - one refused address must not stop the round
                logger.warning("acknowledgement for request %s was not sent: %s", request_id, type(exc).__name__)
                continue
            async with session() as db:
                (await db.get(Request, request_id)).ack_sent_at = utcnow()
            done["acknowledged"] += 1
    return done


async def new_questions() -> list[dict[str, Any]]:
    """The questions the owner has not been told about yet, oldest first."""
    async with session() as db:
        rows = (await db.execute(
            select(Request, Subscriber.email).join(Subscriber)
            .where(Request.status == "received", Request.digested_at.is_(None)).order_by(Request.id))).all()
    return [{"id": r.id, "received_at": r.queued_at, "email": email, "lang": r.lang, "question": r.question, "guard": r.guard or {}}
            for r, email in rows]


async def digest_recipients() -> list[str]:
    if settings.digest_to.strip():
        return [a.strip() for a in settings.digest_to.split(",") if a.strip()]
    async with session() as db:
        return list((await db.execute(select(Subscriber.email).where(Subscriber.role == "owner"))).scalars())


async def send_digest_if_due(*, force: bool = False) -> int:
    """Mail the owner the new questions, once a day and only when there are any. Returns how many
    questions the mail listed (0 when nothing was sent). ``force`` skips the hour and the
    once-a-day rule, for the command line."""
    now = utcnow()
    if not force:
        if now.hour < settings.digest_hour_utc:
            return 0
        async with session() as db:
            last = await db.scalar(select(func.max(Request.digested_at)))
        if last is not None and last.astimezone(timezone.utc).date() == now.date():
            return 0
    questions = await new_questions()
    if not questions:
        return 0
    recipients = await digest_recipients()
    if not recipients:
        logger.warning("%s new question(s), but there is nobody to tell: set DIGEST_TO or file something as the owner", len(questions))
        return 0
    message = mail.digest(questions, now)
    await ResendService().send(to=recipients, subject=message["subject"], html=message["html"], text=message["text"],
                               from_=settings.mail_from, tags={"kind": "questions_digest"})
    async with session() as db:
        for row in (await db.execute(select(Request).where(Request.id.in_([q["id"] for q in questions])))).scalars():
            row.digested_at = now
    return len(questions)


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
