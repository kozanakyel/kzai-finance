"""Who uses Kirke Studio: the owner and the guests the owner let in from the waitlist.

    ensure_owner   the owner's row, made from STUDIO_OWNER_EMAIL on first use; rows from before members
                   existed (chats, memory, research) become the owner's
    by_email       the member a login belongs to (any status)
    request_access a visitor's request from kirkeai.org/studio: a pending row, or what already stands
    add            the owner lets someone in directly (no request): an active guest
    decide         approve (active, with a trial budget), reject, revoke
    listing        every member with what they have spent, for the owner's Members panel

A guest's budget is a one-time trial in dollars (settings.studio_guest_budget_usd), not monthly. The login
(Cloudflare Access) lets in only the emails in its list, which app/studio/access.py keeps in step with the
active rows here; Studio checks this table on every request all the same.
"""
from __future__ import annotations

import re
from contextvars import ContextVar
from dataclasses import dataclass
from datetime import timedelta
from typing import Any, Literal

from sqlalchemy import Float, cast, func, select, update

from app.config.settings import settings
from app.infra.db.models import Conversation, ConversationMessage, MemoryItem, ResearchNote, ResearchSource, StudioMember
from app.infra.db.session import session
from app.shared.clock import utcnow
from app.shared.errors import QueueRuleError

EMAIL = re.compile(r"^[^@\s]{1,64}@[^@\s]+\.[^@\s]{2,}$")
Action = Literal["approve", "reject", "revoke"]
_OWNER: dict[str, Any] = {"id": None, "email": None}

# The member whose Studio turn is running. A turn sets it before Kirke runs, so every tool and sub-agent in
# the turn (memory, the research store) reads and writes only that member's rows. Routes pass ids explicitly.
current_id: ContextVar[int | None] = ContextVar("studio_member_id", default=None)


def scope(member_id: int | None) -> int | None:
    """The member a store call is for: the one given, else the one whose turn is running (None outside Studio)."""
    return member_id if member_id is not None else current_id.get()


@dataclass(frozen=True)
class Member:
    id: int
    email: str
    name: str | None
    role: str
    status: str
    budget_usd: float | None

    @property
    def is_owner(self) -> bool:
        return self.role == "owner"

    @property
    def active(self) -> bool:
        return self.status == "active"

    @property
    def display_name(self) -> str:
        return self.name or self.email.split("@", 1)[0]

    def as_dict(self) -> dict[str, Any]:
        return {"id": self.id, "email": self.email, "name": self.display_name, "role": self.role, "status": self.status,
                "budget_usd": self.budget_usd}


def _member(row: StudioMember) -> Member:
    return Member(row.id, row.email, row.name, row.role, row.status, row.budget_usd)


def normal_email(email: str) -> str:
    email = (email or "").strip().lower()
    if not EMAIL.match(email) or len(email) > 320:
        raise QueueRuleError("that is not an email address")
    return email


def owner_email() -> str:
    return (settings.studio_owner_email or ("dev@localhost" if settings.studio_dev_no_auth else "")).strip().lower()


async def ensure_owner() -> Member | None:
    """The owner's row (made on first use). The first time in a process, rows from before Studio had members
    are given to the owner: Studio's chats, memory items, research sources and notes."""
    email = owner_email()
    if not email:
        return None
    async with session() as db:
        row = (await db.execute(select(StudioMember).where(StudioMember.email == email))).scalar_one_or_none()
        if row is None:
            row = StudioMember(email=email, name=settings.studio_owner_name, role="owner", status="active", source="owner",
                               decided_at=utcnow())
            db.add(row)
            await db.flush()
        elif row.role != "owner" or row.status != "active":
            row.role, row.status = "owner", "active"
        member = _member(row)
        if _OWNER["id"] != row.id or _OWNER["email"] != email:
            await db.execute(update(Conversation).where(Conversation.member_id.is_(None), Conversation.agent.like("kirke%"))
                             .values(member_id=row.id))
            for table in (MemoryItem, ResearchSource, ResearchNote):
                await db.execute(update(table).where(table.member_id.is_(None)).values(member_id=row.id))
            _OWNER.update(id=row.id, email=email)
    return member


async def by_email(email: str) -> Member | None:
    email = (email or "").strip().lower()
    if email and email == owner_email():
        return await ensure_owner()
    async with session() as db:
        row = (await db.execute(select(StudioMember).where(StudioMember.email == email))).scalar_one_or_none()
    return _member(row) if row else None


async def get(member_id: int) -> Member | None:
    async with session() as db:
        row = await db.get(StudioMember, member_id)
    return _member(row) if row else None


async def row(member_id: int) -> dict[str, Any] | None:
    """One member with the invite flow's marks (what went out, what is synced)."""
    async with session() as db:
        r = await db.get(StudioMember, member_id)
    return _full(r) if r else None


async def request_access(email: str, note: str | None = None) -> str:
    """A request from the waitlist form. Returns what stands now:
    ``received`` (new), ``pending`` (asked before, not decided), ``member`` (already in), ``closed`` (rejected or
    revoked: the owner decides again only if they reopen it), ``full_today`` (too many new requests today)."""
    email = normal_email(email)
    note = " ".join((note or "").split())[:600] or None
    async with session() as db:
        row = (await db.execute(select(StudioMember).where(StudioMember.email == email))).scalar_one_or_none()
        if row is not None:
            return {"pending": "pending", "active": "member"}.get(row.status, "closed")
        since = utcnow() - timedelta(days=1)
        today = await db.scalar(select(func.count(StudioMember.id)).where(StudioMember.requested_at >= since,
                                                                          StudioMember.source == "waitlist"))
        if (today or 0) >= settings.studio_waitlist_per_day:
            return "full_today"
        db.add(StudioMember(email=email, note=note, role="guest", status="pending", source="waitlist"))
    return "received"


async def add(email: str, *, name: str | None = None, budget_usd: float | None = None) -> Member:
    """The owner lets someone in without a request (or approves an existing row)."""
    email = normal_email(email)
    async with session() as db:
        row = (await db.execute(select(StudioMember).where(StudioMember.email == email))).scalar_one_or_none()
        if row is None:
            row = StudioMember(email=email, role="guest", status="pending", source="owner")
            db.add(row)
            await db.flush()
        if name:
            row.name = name[:120]
        member_id = row.id
    return await decide(member_id, "approve", budget_usd=budget_usd)


async def decide(member_id: int, action: Action, *, budget_usd: float | None = None) -> Member:
    async with session() as db:
        row = await db.get(StudioMember, member_id)
        if row is None:
            raise QueueRuleError(f"there is no member {member_id}")
        if row.role == "owner":
            raise QueueRuleError("the owner's own row cannot be changed here")
        if action == "approve":
            row.status = "active"
            row.budget_usd = float(budget_usd if budget_usd is not None else (row.budget_usd or settings.studio_guest_budget_usd))
            row.exhausted_at = None
        elif action == "reject":
            if row.status == "active":
                raise QueueRuleError("this guest is active: revoke them instead")
            row.status = "rejected"
        elif action == "revoke":
            row.status = "revoked"
        else:
            raise QueueRuleError(f"unknown action {action!r}")
        row.decided_at = utcnow()
        row.access_synced_at = None
        return _member(row)


async def set_budget(member_id: int, budget_usd: float) -> Member:
    async with session() as db:
        row = await db.get(StudioMember, member_id)
        if row is None or row.role == "owner":
            raise QueueRuleError(f"there is no guest {member_id}")
        row.budget_usd = max(0.0, float(budget_usd))
        row.exhausted_at = None
        return _member(row)


async def mark(member_id: int, field: str) -> None:
    if field not in ("owner_mailed_at", "acked_at", "welcomed_at", "exhausted_at", "access_synced_at"):
        raise ValueError(field)
    async with session() as db:
        await db.execute(update(StudioMember).where(StudioMember.id == member_id).values({field: utcnow()}))


async def unmarked(field: str, *, status: str | None = None, limit: int = 20) -> list[dict[str, Any]]:
    """Rows still waiting for a mail (or a sync): ``field`` is empty."""
    column = getattr(StudioMember, field)
    async with session() as db:
        q = select(StudioMember).where(column.is_(None), StudioMember.role == "guest")
        if status:
            q = q.where(StudioMember.status == status)
        rows = (await db.execute(q.order_by(StudioMember.id).limit(limit))).scalars().all()
    return [_full(r) for r in rows]


def _full(r: StudioMember) -> dict[str, Any]:
    return {**_member(r).as_dict(), "note": r.note, "source": r.source,
            "requested_at": r.requested_at.isoformat() if r.requested_at else None,
            "decided_at": r.decided_at.isoformat() if r.decided_at else None,
            "exhausted": r.exhausted_at is not None, "access_synced": r.access_synced_at is not None,
            "owner_mailed": r.owner_mailed_at is not None, "acked": r.acked_at is not None,
            "welcomed": r.welcomed_at is not None}


async def spent(member_id: int) -> float:
    """Every dollar a member's Studio chats have cost, deleted chats included."""
    usd = cast(ConversationMessage.cost["total_usd"].astext, Float)
    async with session() as db:
        total = await db.scalar(select(func.coalesce(func.sum(usd), 0.0))
                                .join(Conversation, Conversation.id == ConversationMessage.conversation_id)
                                .where(Conversation.member_id == member_id))
    return round(float(total or 0.0), 4)


async def listing() -> list[dict[str, Any]]:
    """Every member, pending first, then active, then the rest; each with what they have spent."""
    order = {"pending": 0, "active": 1, "revoked": 2, "rejected": 3}
    async with session() as db:
        rows = (await db.execute(select(StudioMember).order_by(StudioMember.id.desc()))).scalars().all()
    out = []
    for r in rows:
        item = _full(r)
        item["spent_usd"] = await spent(r.id) if r.status in ("active", "revoked") else 0.0
        out.append(item)
    return sorted(out, key=lambda m: (m["role"] != "owner", order.get(m["status"], 9)))
