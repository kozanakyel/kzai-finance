"""What only the owner's word does: publish a weekly draft, send an answer, or discard a draft.

The owner reads the draft from the link in his mail and tells his Claude session; the session runs
one of these on the server:

    python main.py publish 12      the weekly draft of run 12 becomes its issue on kirkeai.org/weekly
    python main.py send 15         the answer of run 15 is mailed to the person who asked
    python main.py discard 15      the draft is dropped (an answered question goes back to waiting)
"""
from __future__ import annotations

from typing import Any

from app.config.settings import settings
from app.documents.types import PRINTED_TIERS, Publication
from app.infra.db.models import Request, Run, Subscriber
from app.infra.db.session import session
from app.infra.mail.resend import ResendService
from app.infra.storage.base import public_link, report_storage, weekly_issue_prefix
from app.workflows.owner_mail import plain_text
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


async def publish(run_id: int, *, store=None) -> dict[str, Any]:
    """The weekly draft of ``run_id`` becomes the issue its page was printed as."""
    from app.documents.render import plain
    from app.documents.store import next_issue_number, publish_issue

    store = store or report_storage()
    row = await _draft(run_id, "weekly")
    publication = Publication(**row.output["publication"])
    number = row.output.get("number") or await next_issue_number(store)
    now = utcnow()
    entry = {"title": plain(publication.title), "dek": plain(publication.dek), "window_start": str(row.window_start),
             "window_end": str(row.window_end), "published_at": now.strftime("%Y-%m-%dT%H:%M:%SZ")}
    try:
        url = await publish_issue(store, row.draft_key, int(number), entry)
    except ValueError as exc:
        raise QueueRuleError(f"run {run_id} cannot be published: {exc}") from exc
    async with session() as db:
        saved = await db.get(Run, run_id)
        saved.status, saved.issue_number, saved.public_key, saved.published_at = "published", int(number), weekly_issue_prefix(int(number)), now
    return {"run_id": run_id, "issue": int(number), "url": url}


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
    prepared = row.output.get("mail") or {}
    unsubscribe = f"{settings.public_base_url.rstrip('/')}/unsubscribe?token={subscriber.unsub_token}"
    mail = answer_mail(publication, link, unsubscribe, question=request.question,
                       pdf_link=f"{link}/report.pdf" if publication.tier in PRINTED_TIERS else None,
                       subject=prepared.get("subject"), note=prepared.get("note"))
    message_id = await ResendService().send(to=[subscriber.email], subject=mail["subject"], html=mail["html"],
                                            text=mail.get("text") or plain_text(mail["html"]), from_=settings.mail_from,
                                            tags={"kind": "answer"})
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
