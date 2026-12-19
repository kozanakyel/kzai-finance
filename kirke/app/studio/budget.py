"""The month's budget: what Kirke has spent since the 1st (UTC), and the mode that follows from it.

    spent_this_month  every Studio turn (conversation_messages.cost) and every other run's bill
                      (weekly issues, answers) created this month; old ``main.py chat`` turns count
                      through their conversation rows too
    mode_for          normal below eco_at of the budget, eco below deepseek_at, deepseek below 100%,
                      stop at the budget
    model_for         the model a Studio agent runs on in a mode (config/models.yaml studio_modes); past the
                      budget the after-budget chain (app/infra/llm/chain.py)

Nothing here blocks a weekly issue: the weekly flow keeps its own cap. Studio is what slows down.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Literal

from sqlalchemy import Float, cast, func, select

from app.config.settings import settings
from app.infra.db.models import Conversation, ConversationMessage, ConversationSummary, Run
from app.infra.db.session import session
from app.infra.llm.models import model_table, role
from app.shared.clock import utcnow

Mode = Literal["normal", "eco", "deepseek", "stop"]


def month_start(now: datetime | None = None) -> datetime:
    now = now or utcnow()
    return datetime(now.year, now.month, 1, tzinfo=timezone.utc)


async def spent_this_month(now: datetime | None = None) -> dict[str, float]:
    """Dollars spent since the 1st, by where they went."""
    start = month_start(now)
    usd = cast(ConversationMessage.cost["total_usd"].astext, Float)
    async with session() as db:
        chats = await db.scalar(select(func.coalesce(func.sum(usd), 0.0)).where(ConversationMessage.created_at >= start))
        summaries = await db.scalar(select(func.coalesce(func.sum(cast(ConversationSummary.cost["total_usd"].astext, Float)), 0.0))
                                    .where(ConversationSummary.created_at >= start))
        runs = await db.scalar(select(func.coalesce(func.sum(cast(Run.cost["total_usd"].astext, Float)), 0.0))
                               .where(Run.created_at >= start, Run.kind.notin_(("chat", "studio"))))
    out = {"chat": round(float(chats or 0), 4), "compaction": round(float(summaries or 0), 4), "runs": round(float(runs or 0), 4)}
    out["total"] = round(sum(out.values()), 4)
    return out


def mode_for(spent: float, budget: float | None = None) -> Mode:
    budget = budget if budget is not None else settings.studio_monthly_budget_usd
    if budget <= 0:
        return "normal"
    share = spent / budget
    if share >= 1.0:
        return "stop"
    if share >= settings.studio_deepseek_at:
        return "deepseek"
    if share >= settings.studio_eco_at:
        return "eco"
    return "normal"


def model_for(role_name: str, mode: Mode) -> str:
    """``provider:model`` of a Studio agent in a mode; the role's own model in normal mode. Past the budget
    (stop) every Studio agent runs on the after-budget chain (free models first, then the cheapest paid ones)."""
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

    @property
    def left_usd(self) -> float:
        return round(max(0.0, self.budget_usd - self.spent["total"]), 4)

    def as_dict(self) -> dict:
        return {"budget_usd": self.budget_usd, "spent": self.spent, "left_usd": self.left_usd, "mode": self.mode,
                "eco_at": settings.studio_eco_at, "deepseek_at": settings.studio_deepseek_at,
                "turn_cap_usd": settings.studio_turn_cap_usd, "model": model_for("studio", self.mode)}


async def current() -> Budget:
    spent = await spent_this_month()
    return Budget(settings.studio_monthly_budget_usd, spent, mode_for(spent["total"]))


async def conversations_cost() -> list[dict]:
    """Per conversation: turns and dollars, newest first (the cost panel)."""
    usd = cast(ConversationMessage.cost["total_usd"].astext, Float)
    async with session() as db:
        rows = (await db.execute(select(Conversation.id, Conversation.title, func.count(ConversationMessage.id), func.coalesce(func.sum(usd), 0.0))
                                 .join(ConversationMessage, ConversationMessage.conversation_id == Conversation.id, isouter=True)
                                 .group_by(Conversation.id).order_by(Conversation.updated_at.desc()).limit(50))).all()
    return [{"id": r[0], "title": r[1], "turns": r[2], "usd": round(float(r[3]), 4)} for r in rows]
