"""Who asks: the subscriber row behind an email, and the one-open-question rule.

A question left on the site is stored as ``received`` and waits for a person
(``app/intake/questions.py``). Nothing here writes an answer.
"""
from __future__ import annotations

import secrets

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.infra.db.models import Request, Subscriber
from app.infra.storage.base import new_code
from app.shared.clock import utcnow

# The language a reader wrote the question in. Kirke answers in English either way.
LANGUAGES = ("en", "tr")
OPEN_REQUEST = ("received", "answering", "answered")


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
    return bool(waiting)
