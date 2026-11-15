"""What only the owner's word does: publish a weekly draft, send an answer, or discard a draft.

The owner reads the draft from the link in his mail and tells his Claude session; the session runs
one of these on the server:

    python main.py publish 12      the weekly draft of run 12 becomes the next issue on kirkeai.org/weekly
    python main.py send 15         the answer of run 15 is mailed to the person who asked
    python main.py discard 15      the draft is dropped (an answered question goes back to waiting)
"""
from __future__ import annotations

import json
from typing import Any

from sqlalchemy import func, select

from app.config.settings import settings
from app.documents.types import Publication
from app.infra.db.models import Request, Run, Subscriber
from app.infra.db.session import session
from app.infra.mail.resend import ResendService
from app.infra.storage.base import WEEKLY_INDEX, public_link, report_storage, weekly_issue_prefix
from app.runs.common import plain_text
from app.shared.clock import utcnow
from app.shared.errors import QueueRuleError


async def _draft(run_id: int, kind: str) -> Run:
    async with session() as db:
        row = await db.get(Run, run_id)
    if row is None:
        raise QueueRuleError(f"there is no run {run_id}")
    if row.kind != kind:
        raise QueueRuleError(f"run {run_id} is a {row.kind} run, not {kind}")
    if row.status != "draft" or not row.draft_key or not row.output:
        raise QueueRuleError(f"run {run_id} is {row.status}; only a stored draft can go out")
    return row


async def next_issue_number(store) -> int:
    async with session() as db:
        in_db = await db.scalar(select(func.max(Run.issue_number)))
    try:
        index = json.loads(await store.get(WEEKLY_INDEX))
        listed = max((int(e.get("number", 0)) for e in (index if isinstance(index, list) else index.get("issues", []))), default=0)
    except Exception:  # noqa: BLE001 - no index yet
        listed = 0
    return max(in_db or 0, listed) + 1


async def publish(run_id: int, *, store=None) -> dict[str, Any]:
    """The weekly draft of ``run_id`` becomes the next issue."""
    from app.documents.store import publish_issue

    store = store or report_storage()
    row = await _draft(run_id, "weekly")
    publication = Publication(**row.output["publication"])
    number = await next_issue_number(store)
    now = utcnow()
    entry = {"number": number, "title": publication.title, "dek": publication.dek,
             "window_start": str(row.window_start), "window_end": str(row.window_end), "published_at": now.isoformat()}
    url = await publish_issue(store, row.draft_key, number, entry)
    async with session() as db:
        saved = await db.get(Run, run_id)
        saved.status, saved.issue_number, saved.public_key, saved.published_at = "published", number, weekly_issue_prefix(number), now
    return {"run_id": run_id, "issue": number, "url": url}


async def send(run_id: int) -> dict[str, Any]:
    """Mail the answer of ``run_id`` to the person who asked."""
    from app.documents.mail import answer_mail

    row = await _draft(run_id, "answer")
    async with session() as db:
        request = await db.get(Request, row.request_id) if row.request_id else None
        subscriber = await db.get(Subscriber, request.subscriber_id) if request else None
    if request is None or subscriber is None:
        raise QueueRuleError(f"run {run_id} has no question or no address to send to")
    publication = Publication(**row.output["publication"])
    link = public_link(row.draft_key)
    unsubscribe = f"{settings.public_base_url.rstrip('/')}/unsubscribe?token={subscriber.unsub_token}"
    mail = answer_mail(publication, link, unsubscribe)
    prepared = row.output.get("mail") or {}
    if prepared.get("subject"):
        mail["subject"] = prepared["subject"]
    message_id = await ResendService().send(to=[subscriber.email], subject=mail["subject"], html=mail["html"],
                                            text=plain_text(mail["html"]), from_=settings.mail_from, tags={"kind": "answer"})
    async with session() as db:
        saved = await db.get(Run, run_id)
        saved.status, saved.public_key, saved.published_at = "sent", row.draft_key, utcnow()
        asked = await db.get(Request, row.request_id)
        asked.status = "sent"
    return {"run_id": run_id, "to": subscriber.email, "link": link, "message_id": message_id}


async def discard(run_id: int) -> dict[str, Any]:
    async with session() as db:
        row = await db.get(Run, run_id)
        if row is None:
            raise QueueRuleError(f"there is no run {run_id}")
        if row.status in ("published", "sent"):
            raise QueueRuleError(f"run {run_id} is already {row.status}")
        row.status = "discarded"
        if row.request_id:
            request = await db.get(Request, row.request_id)
            if request is not None and request.status in ("answering", "answered"):
                request.status = "received"
    return {"run_id": run_id, "status": "discarded"}
