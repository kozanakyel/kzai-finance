"""The invite flow's mails and syncs: waitlist request -> owner mail -> approve -> Access list + welcome mail.

    on_request     a pending row from kirkeai.org/studio: mail the owner (link to Studio's Members panel) and
                   tell the visitor their request is in
    on_decided     after the owner approves or revokes: sync the Access list, welcome a new guest
    on_exhausted   a guest's trial is used up: mail the owner once
    run_if_due     the worker's step: whatever above did not go out yet (no key then, a failed send), retried
                   every round

kirke-api (which holds no mail key) only stores the request; the worker and Studio send. Every mail is logged,
never fatal, and marked on the member row when it went out, so nothing is sent twice.
"""
from __future__ import annotations

from html import escape
from typing import Any

from app.config.settings import settings
from app.infra.mail.resend import ResendService
from app.shared.logger import get_logger
from app.studio import access, members
from app.workflows.owner_mail import mail_owner, plain_text

logger = get_logger("studio")

STYLE = "font-family:Georgia,serif;font-size:16px;line-height:1.55;color:#1d1a17;max-width:560px"


def _page(body: str) -> str:
    return (f'<div style="{STYLE}">{body}<p style="color:#8e8678;font-size:13px;margin-top:28px">'
            "Kirke · a letter from KZAI. Research, not investment advice.</p></div>")


def members_url() -> str:
    return f"{settings.studio_public_url.rstrip('/')}/?members"


def owner_request_mail(m: dict[str, Any]) -> dict[str, str]:
    note = f"<p><b>Their note:</b> {escape(m['note'])}</p>" if m.get("note") else ""
    html = _page(f"<p><b>{escape(m['email'])}</b> asks for a seat at Kirke Studio.</p>{note}"
                 f"<p>Approve gives them a one-time trial of ${settings.studio_guest_budget_usd:.0f}; "
                 "it stops when the trial is used up.</p>"
                 f'<p><a href="{members_url()}">Approve or reject in Studio</a></p>')
    return {"subject": f"Kirke Studio: {m['email']} asks for a seat", "html": html}


def ack_mail() -> dict[str, str]:
    html = _page("<p>Thank you. Your request for a seat at Kirke Studio is in.</p>"
                 "<p>A person reads every request and will write to you when a seat opens. "
                 "There is nothing to pay and nothing to install.</p>")
    return {"subject": "Kirke Studio: your request is in", "html": html}


def welcome_mail(m: dict[str, Any]) -> dict[str, str]:
    budget = m.get("budget_usd") or settings.studio_guest_budget_usd
    url = settings.studio_public_url.rstrip("/")
    html = _page("<p>You have a seat at Kirke Studio.</p>"
                 f'<p>Open <a href="{url}">{escape(url.removeprefix("https://"))}</a> and sign in with this email '
                 "address: a one-time code comes to this inbox.</p>"
                 "<p>Ask Kirke why the market moved. It sends its research desks out, reads KZAI's simulated crowd and "
                 "answers with sources you can open and charts you can play with. Your chats and Kirke's memory of "
                 "you are your own.</p>"
                 f"<p>Your seat comes with a one-time trial of ${budget:.0f} of model time. Studio shows what is left; "
                 "when it is used up, the chat stops.</p>")
    return {"subject": "Your seat at Kirke Studio", "html": html}


def exhausted_mail(m: dict[str, Any], spent: float) -> dict[str, str]:
    html = _page(f"<p><b>{escape(m['email'])}</b> has used their Kirke Studio trial: ${spent:.2f} of "
                 f"${(m.get('budget_usd') or settings.studio_guest_budget_usd):.2f}. Their chat is stopped.</p>"
                 f'<p>To let them go on, raise their budget in <a href="{members_url()}">Studio\'s Members panel</a>; '
                 "otherwise nothing needs doing.</p>")
    return {"subject": f"Kirke Studio: {m['email']} used their trial", "html": html}


async def _send(to: str, mail: dict[str, str], tag: str) -> bool:
    service = ResendService()
    if not service.configured:
        logger.warning("studio mail not sent (%s): no RESEND_API_KEY", tag)
        return False
    try:
        await service.send(to=[to], subject=mail["subject"], html=mail["html"], text=plain_text(mail["html"]),
                           from_=settings.mail_from, tags={"kind": tag})
        return True
    except Exception as exc:  # noqa: BLE001
        logger.warning("studio mail failed (%s): %s", tag, exc)
        return False


async def on_request(m: dict[str, Any]) -> None:
    if not m.get("owner_mailed") and await mail_owner(owner_request_mail(m), "studio-request"):
        await members.mark(m["id"], "owner_mailed_at")
    if not m.get("acked") and await _send(m["email"], ack_mail(), "studio-ack"):
        await members.mark(m["id"], "acked_at")


async def on_decided(m: dict[str, Any], *, welcomed: bool = False) -> dict[str, bool]:
    """Sync the Access list for a decided row; welcome a guest who has not been welcomed yet."""
    out = {"synced": False, "welcomed": welcomed}
    if m["status"] == "active":
        out["synced"] = await access.sync(m["email"], allow=True)
    elif m["status"] == "revoked":
        out["synced"] = await access.sync(m["email"], allow=False)
    else:                       # rejected (never on the list) or pending: nothing to change at Cloudflare
        out["synced"] = True
    if out["synced"]:
        await members.mark(m["id"], "access_synced_at")
    if m["status"] == "active" and not welcomed and out["synced"]:
        # Welcome only once the door is open, so the guest's first try works.
        if await _send(m["email"], welcome_mail(m), "studio-welcome"):
            await members.mark(m["id"], "welcomed_at")
            out["welcomed"] = True
    return out


async def on_exhausted(member: members.Member, spent: float) -> None:
    if await mail_owner(exhausted_mail(member.as_dict(), spent), "studio-exhausted"):
        await members.mark(member.id, "exhausted_at")


async def run_if_due() -> dict[str, int]:
    """The worker's step: owner mails and acks for new requests, Access syncs and welcomes still owed."""
    done = {"requests": 0, "synced": 0, "welcomed": 0}
    for m in await members.unmarked("owner_mailed_at", status="pending"):
        await on_request(m)
        done["requests"] += 1
    for m in await members.unmarked("access_synced_at"):
        if m["status"] == "pending":
            continue
        result = await on_decided(m, welcomed=True)      # welcomes are owed only where welcomed_at is empty
        done["synced"] += int(result["synced"])
    for m in await members.unmarked("welcomed_at", status="active"):
        if m["access_synced"]:
            result = await on_decided(m)
            done["welcomed"] += int(result["welcomed"])
    return done
