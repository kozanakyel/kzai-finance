"""The owner's daily list of new questions: one mail a day, at or after DIGEST_HOUR_UTC, only when
there is something new. No model: the guard's reading is already stored with each question.
"""
from __future__ import annotations

from datetime import timezone
from typing import Any

from sqlalchemy import func, select

from app.config.settings import settings
from app.infra.db.models import Request, Subscriber
from app.infra.db.session import session
from app.infra.mail.resend import ResendService
from app.intake import mail
from app.shared.clock import utcnow
from app.shared.logger import get_logger

logger = get_logger("digest")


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


async def run_if_due() -> int:
    """The worker's step: the list, when it is due."""
    return await send_digest_if_due()
