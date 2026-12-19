"""Conversations and their turns. Each turn's new messages are one row, in Pydantic AI's own JSON,
so a later turn loads the whole history back exactly as the model saw it.

    create          a new conversation (and, by the chat flow, its run row)
    load_messages   every message so far, oldest first, as ModelMessage objects
    append          one turn's new messages, with the turn's cost
    conversations   the latest chats, for ``main.py chat --list``
"""
from __future__ import annotations

from typing import Any

from pydantic_ai.messages import ModelMessage, ModelMessagesTypeAdapter
from pydantic_core import to_jsonable_python
from sqlalchemy import func, select, update

from app.infra.db.models import Conversation, ConversationMessage, ConversationSummary
from app.infra.db.session import session
from app.shared.clock import utcnow
from app.shared.text import no_nul
from app.shared.errors import QueueRuleError


async def create(*, agent: str = "chat", title: str | None = None, run_id: int | None = None,
                 member_id: int | None = None) -> int:
    async with session() as db:
        row = Conversation(agent=agent, title=title, run_id=run_id, member_id=member_id)
        db.add(row)
        await db.flush()
        return row.id


async def get(conversation_id: int) -> dict[str, Any]:
    async with session() as db:
        row = await db.get(Conversation, conversation_id)
        if row is None:
            raise QueueRuleError(f"there is no conversation {conversation_id}")
        return {"id": row.id, "agent": row.agent, "title": row.title, "run_id": row.run_id, "member_id": row.member_id}


async def set_run(conversation_id: int, run_id: int) -> None:
    async with session() as db:
        (await db.get(Conversation, conversation_id)).run_id = run_id


async def load_messages(conversation_id: int) -> list[ModelMessage]:
    async with session() as db:
        turns = (await db.scalars(select(ConversationMessage.messages).where(ConversationMessage.conversation_id == conversation_id)
                                  .order_by(ConversationMessage.seq))).all()
    return [m for turn in turns for m in ModelMessagesTypeAdapter.validate_python(turn)]


async def append(conversation_id: int, messages: list[ModelMessage], *, cost: dict[str, Any] | None = None,
                 title: str | None = None) -> int:
    """Store one turn's new messages; returns the turn's number (1, 2, ...)."""
    async with session() as db:
        last = await db.scalar(select(func.max(ConversationMessage.seq)).where(ConversationMessage.conversation_id == conversation_id))
        seq = (last or 0) + 1
        db.add(ConversationMessage(conversation_id=conversation_id, seq=seq, messages=no_nul(to_jsonable_python(messages)), cost=cost))
        row = await db.get(Conversation, conversation_id)
        row.updated_at = utcnow()
        if title and not row.title:
            row.title = title[:120]
        return seq


async def conversations(limit: int = 20, *, member_id: int | None = None) -> list[dict[str, Any]]:
    """The latest chats; with ``member_id`` only that Studio member's."""
    q = select(Conversation)
    if member_id is not None:
        q = q.where(Conversation.member_id == member_id)
    async with session() as db:
        rows = (await db.scalars(q.order_by(Conversation.updated_at.desc()).limit(limit))).all()
    return [{"id": r.id, "agent": r.agent, "title": r.title, "updated_at": r.updated_at} for r in rows]


async def rename(conversation_id: int, title: str) -> None:
    """Set a chat's title by hand; a turn never overwrites a title once it is set."""
    async with session() as db:
        await db.execute(update(Conversation).where(Conversation.id == conversation_id).values(title=title[:120]))


async def erase(conversation_id: int, *, mark_agent: str = "deleted") -> None:
    """Delete what a chat said but keep what it cost, so the month's budget still counts it.

    The words (messages and summaries) are wiped; the rows stay with their cost; the chat leaves every list.
    """
    async with session() as db:
        await db.execute(update(ConversationMessage).where(ConversationMessage.conversation_id == conversation_id)
                         .values(messages=[]))
        await db.execute(update(ConversationSummary).where(ConversationSummary.conversation_id == conversation_id)
                         .values(text=""))
        await db.execute(update(Conversation).where(Conversation.id == conversation_id)
                         .values(agent=mark_agent[:40], title="(deleted chat)"))
