"""Intake, every worker round: the guard reads each new question, and the asker is acknowledged.

The guard is a model (agents/guard/, Jev through OpenRouter), so this is an agentic workflow; it
decides nothing: the reading is stored with the question for the owner. Each step is saved as soon
as it is done; a guard that could not answer is tried again next round.
"""
from __future__ import annotations

from sqlalchemy import select

from app.config.settings import settings
from app.infra.db.models import Request, Subscriber
from app.infra.db.session import session
from app.infra.mail.resend import ResendService
from app.intake import mail
from app.intake.guard import read_question
from app.shared.clock import utcnow
from app.shared.logger import get_logger

logger = get_logger("intake")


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
            message = mail.acknowledgement(question, token)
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


async def run_if_due() -> dict[str, int]:
    """The worker's step: every round."""
    return await handle_received()
