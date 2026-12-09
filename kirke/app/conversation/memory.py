"""What the owner asked Kirke to remember across chats. Short facts, never secrets; forgetting
dates the row instead of deleting it, so the record shows what was once kept."""
from __future__ import annotations

from typing import Any

from sqlalchemy import select

from app.infra.db.models import Memory
from app.infra.db.session import session
from app.shared.clock import utcnow

MAX_MEMORIES = 50
MAX_CHARS = 400


async def remember(text: str, *, conversation_id: int | None = None) -> int:
    async with session() as db:
        row = Memory(text=text.strip()[:MAX_CHARS], conversation_id=conversation_id)
        db.add(row)
        await db.flush()
        return row.id


async def forget(memory_id: int) -> bool:
    async with session() as db:
        row = await db.get(Memory, memory_id)
        if row is None or row.forgotten_at is not None:
            return False
        row.forgotten_at = utcnow()
        return True


async def memories(limit: int = MAX_MEMORIES) -> list[dict[str, Any]]:
    """The facts still kept, oldest first."""
    async with session() as db:
        rows = (await db.scalars(select(Memory).where(Memory.forgotten_at.is_(None)).order_by(Memory.id).limit(limit))).all()
    return [{"id": r.id, "text": r.text} for r in rows]


def memory_text(kept: list[dict[str, Any]]) -> str:
    if not kept:
        return "Nothing is kept in memory yet."
    lines = "\n".join(f"- [M{m['id']}] {m['text']}" for m in kept)
    return f"What the owner asked you to remember (use it, cite nothing from it as evidence):\n{lines}"
