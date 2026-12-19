"""Budgets: the owner's month and each guest's one-time trial, and the mode that follows from each.

    spent_this_month  the owner's pot: the owner's Studio turns (conversation_messages.cost) and their chat
                      summaries, and every other run's bill (weekly issues, answers) created this month; old
                      ``main.py chat`` turns (no member) count here too. Guests' turns do not.
    spent_by_guest    a guest's trial: every turn and summary of their chats, ever (the trial is not monthly)
    mode_for          normal below eco_at of the budget, eco below deepseek_at, deepseek below 100%,
                      stop at the budget; a guest goes from eco straight to stop (no after-budget chain)
    model_for         the model a Studio agent runs on in a mode (config/models.yaml studio_modes)
    current           the Budget of one member (the owner's month, or a guest's trial)

Nothing here blocks a weekly issue: the weekly flow keeps its own cap. Studio is what slows down.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Literal

from sqlalchemy import Float, cast, func, or_, select

from app.config.settings import settings
from app.infra.db.models import Conversation, ConversationMessage, ConversationSummary, Run, StudioMember
from app.infra.db.session import session
from app.infra.llm.models import model_table, role
from app.shared.clock import utcnow

Mode = Literal["normal", "eco", "deepseek", "stop"]


def month_start(now: datetime | None = None) -> datetime:
    now = now or utcnow()
    return datetime(now.year, now.month, 1, tzinfo=timezone.utc)


def _not_a_guest():
    """Chats of the owner, or of nobody (CLI chats, rows from before members): not a guest's."""
    guests = select(StudioMember.id).where(StudioMember.role == "guest")
    return or_(Conversation.member_id.is_(None), Conversation.member_id.notin_(guests))


async def spent_this_month(now: datetime | None = None) -> dict[str, float]:
    """The owner's dollars since the 1st, by where they went (guests' trials are not in it)."""
    start = month_start(now)
    usd = cast(ConversationMessage.cost["total_usd"].astext, Float)
    async with session() as db:
        chats = await db.scalar(select(func.coalesce(func.sum(usd), 0.0))
                                .join(Conversation, Conversation.id == ConversationMessage.conversation_id)
                                .where(ConversationMessage.created_at >= start, _not_a_guest()))
        summaries = await db.scalar(select(func.coalesce(func.sum(cast(ConversationSummary.cost["total_usd"].astext, Float)), 0.0))
                                    .join(Conversation, Conversation.id == ConversationSummary.conversation_id)
                                    .where(ConversationSummary.created_at >= start, _not_a_guest()))
        runs = await db.scalar(select(func.coalesce(func.sum(cast(Run.cost["total_usd"].astext, Float)), 0.0))
                               .where(Run.created_at >= start, Run.kind.notin_(("chat", "studio"))))
    out = {"chat": round(float(chats or 0), 4), "compaction": round(float(summaries or 0), 4), "runs": round(float(runs or 0), 4)}
    out["total"] = round(sum(out.values()), 4)
    return out


async def spent_by_guest(member_id: int) -> dict[str, float]:
    """A guest's dollars, ever: their chats' turns and summaries (deleted chats included)."""
    usd = cast(ConversationMessage.cost["total_usd"].astext, Float)
    async with session() as db:
        chats = await db.scalar(select(func.coalesce(func.sum(usd), 0.0))
                                .join(Conversation, Conversation.id == ConversationMessage.conversation_id)
                                .where(Conversation.member_id == member_id))
        summaries = await db.scalar(select(func.coalesce(func.sum(cast(ConversationSummary.cost["total_usd"].astext, Float)), 0.0))
                                    .join(Conversation, Conversation.id == ConversationSummary.conversation_id)
                                    .where(Conversation.member_id == member_id))
    out = {"chat": round(float(chats or 0), 4), "compaction": round(float(summaries or 0), 4), "runs": 0.0}
    out["total"] = round(sum(out.values()), 4)
    return out


def mode_for(spent: float, budget: float | None = None, *, guest: bool = False) -> Mode:
    budget = budget if budget is not None else settings.studio_monthly_budget_usd
    if budget <= 0:
        return "stop" if guest else "normal"
    share = spent / budget
    if share >= 1.0:
        return "stop"
    if share >= settings.studio_deepseek_at and not guest:
        return "deepseek"
    if share >= settings.studio_eco_at:
        return "eco"
    return "normal"


def model_for(role_name: str, mode: Mode) -> str:
    """``provider:model`` of a Studio agent in a mode; the role's own model in normal mode. Past the budget
    (stop) Kirke still answers on the after-budget chain (DeepSeek, then Respan) with no paid tools."""
    if mode == "normal":
        return role(role_name).model
    modes = model_table().get("studio_modes") or {}
    key = modes.get(mode) or "role"
    return role(role_name).model if key == "role" else key


@dataclass(frozen=True)
class Budget:
    budget_usd: float
    spent: dict[str, float]
    mode: Mode
    scope: Literal["month", "trial"] = "month"

    @property
    def left_usd(self) -> float:
        return round(max(0.0, self.budget_usd - self.spent["total"]), 4)

    @property
    def guest(self) -> bool:
        return self.scope == "trial"

    @property
    def turn_cap_usd(self) -> float:
        if not self.guest:
            return settings.studio_turn_cap_usd
        # A guest's turn never spends past what is left of the trial (with a floor so a turn can finish).
        return round(max(0.05, min(settings.studio_guest_turn_cap_usd, self.left_usd)), 4)

    @property
    def blocked(self) -> bool:
        """No turn at all: a guest whose trial is used up. (The owner past the month still answers, cheaply.)"""
        return self.guest and self.mode == "stop"

    def as_dict(self) -> dict:
        return {"budget_usd": self.budget_usd, "spent": self.spent, "left_usd": self.left_usd, "mode": self.mode,
                "scope": self.scope, "eco_at": settings.studio_eco_at, "deepseek_at": settings.studio_deepseek_at,
                "turn_cap_usd": self.turn_cap_usd, "model": model_for("studio", self.mode)}


async def current(member=None) -> Budget:
    """The owner's month (also with no member: CLI, tests), or a guest's one-time trial."""
    if member is not None and not member.is_owner:
        spent = await spent_by_guest(member.id)
        budget = float(member.budget_usd if member.budget_usd is not None else settings.studio_guest_budget_usd)
        return Budget(budget, spent, mode_for(spent["total"], budget, guest=True), scope="trial")
    spent = await spent_this_month()
    return Budget(settings.studio_monthly_budget_usd, spent, mode_for(spent["total"]))


async def conversations_cost(member_id: int | None = None) -> list[dict]:
    """Per conversation (one member's, when given): turns and dollars, newest first (the cost panel)."""
    usd = cast(ConversationMessage.cost["total_usd"].astext, Float)
    q = (select(Conversation.id, Conversation.title, func.count(ConversationMessage.id), func.coalesce(func.sum(usd), 0.0))
         .join(ConversationMessage, ConversationMessage.conversation_id == Conversation.id, isouter=True))
    if member_id is not None:
        q = q.where(Conversation.member_id == member_id)
    async with session() as db:
        rows = (await db.execute(q.group_by(Conversation.id).order_by(Conversation.updated_at.desc()).limit(50))).all()
    return [{"id": r[0], "title": r[1], "turns": r[2], "usd": round(float(r[3]), 4)} for r in rows]
