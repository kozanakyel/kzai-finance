"""Automatic memory: after every Studio turn a small model reads the turn and keeps what should outlive it.

Kirke's own `remember` tool keeps what the member states outright ("write shorter", "remember this"). Most
of what a person shows about themselves is never stated: the frames they like, the charts they ask for, the
work left open. Like Claude Code's auto memory, this step runs after the answer, off the hot path, on the
summariser's model (Haiku; past the budget the after-budget chain): it sees the member's memory as it stands
and the latest turn, and returns at most three changes: add an item, sharpen an existing one, or forget one
that this turn made stale (an open item that got done). Its cost is added to the turn's own bill.

    schedule   start the step in the background after a turn (the stream does not wait for it)
    run        the step itself: read memory and the turn, ask the model, apply the changes
"""
from __future__ import annotations

import asyncio
import logging
from typing import Any, Literal

from pydantic import BaseModel, Field
from pydantic_ai import Agent
from pydantic_ai.messages import ModelMessage
from sqlalchemy import select

from app.config.settings import settings
from app.infra.db.models import ConversationMessage
from app.infra.db.session import session
from app.infra.llm.models import RunCost, build_model, role
from app.studio import memory as memory_store
from app.studio.budget import Mode, model_for

log = logging.getLogger(__name__)

AUTO = "auto"                     # the evidence mark of an item this step kept
MAX_OPS = 3
_tasks: set[asyncio.Task] = set()  # running steps, kept so they are not collected half-way


class Change(BaseModel):
    action: Literal["add", "update", "forget"]
    id: int | None = Field(None, description="the M number of the item to update or forget; empty for add")
    kind: Literal["profile", "preference", "decision", "open", "finding", "hypothesis", "fact"] = "fact"
    text: str = Field("", description="one short English sentence, third person; empty for forget")
    tags: list[str] = Field(default_factory=list, description="up to three short topic words")


class Changes(BaseModel):
    changes: list[Change] = Field(default_factory=list, description="at most three; usually none or one")


PROMPT = """You keep the long-term memory that Kirke, a behavioral-finance research agent, holds about the person it talks to.
You get that memory as it stands (items with their M numbers) and the latest turn of a chat. Return the changes
that turn calls for: at most three, and none when the turn shows nothing lasting. Most turns need none or one.

Keep only what will still matter in a later chat:
- profile: who the person is and how they work: the frames they reach for (game theory, behavioral biases), the
  markets and data they keep coming back to, how expert they are, the language they write in.
- preference: how they want answers: length, charts, scales, tables, tone.
- decision: something they settled.
- open: something they asked for that was not done or is to be continued (a chart that failed, a question left).
- finding / hypothesis: a result or an idea reached together that is worth carrying over, with its evidence id
  (E12) when the turn has one.

Never keep: prices, levels or other market numbers that go stale; what one answer said; secrets, keys, emails;
anything about a third person; anything memory already holds. When a turn sharpens an item, update that item
instead of adding a new one. When this turn did an open item, forget it.

Write each item as one short English sentence about the person ("Prefers ...", "Reads the market through game
theory ..."), whatever language the chat is in. Infer only what the turn shows clearly."""


def turn_text(messages: list[ModelMessage], limit: int = 12_000) -> str:
    """The turn for the step: what the person wrote, which tools ran (and failed), what Kirke answered."""
    lines: list[str] = []
    for message in messages:
        for part in message.parts:
            kind = getattr(part, "part_kind", "")
            if kind == "user-prompt":
                lines.append(f"PERSON: {part.content if isinstance(part.content, str) else '[media]'}")
            elif kind == "tool-call":
                lines.append(f"(tool {part.tool_name})")
            elif kind == "retry-prompt":
                lines.append(f"(tool {getattr(part, 'tool_name', None) or '?'} failed)")
            elif kind == "text":
                lines.append(f"KIRKE: {part.content}")
    text = "\n".join(lines)
    return text if len(text) <= limit else text[: limit // 3] + "\n[...]\n" + text[-2 * limit // 3:]


def memory_text(items: list[dict[str, Any]]) -> str:
    if not items:
        return "(memory is empty)"
    return "\n".join(f"M{m['id']} ({m['kind']}) {m['text']}" for m in items)


async def _apply(changes: list[Change], *, conversation_id: int, member_id: int | None) -> list[dict[str, Any]]:
    done: list[dict[str, Any]] = []
    for change in changes[:MAX_OPS]:
        try:
            if change.action == "add" and change.text.strip():
                item = await memory_store.remember(change.text, change.kind, tags=change.tags[:3], evidence=AUTO,
                                                   conversation_id=conversation_id, member_id=member_id)
                done.append({"action": "add", "id": item["id"]})
            elif change.action == "update" and change.id and change.text.strip():
                item = await memory_store.update_item(change.id, text=change.text, kind=change.kind, member_id=member_id)
                if item:
                    done.append({"action": "update", "id": item["id"]})
            elif change.action == "forget" and change.id:
                if await memory_store.forget(change.id, member_id=member_id):
                    done.append({"action": "forget", "id": change.id})
        except ValueError as exc:
            log.warning("auto memory: %s skipped: %s", change.action, exc)
    return done


async def _bill(conversation_id: int, seq: int, cost_usd: float, model: str) -> None:
    """Add the step's dollars to the turn's own row, so the budget counts them."""
    async with session() as db:
        row = (await db.execute(select(ConversationMessage).where(ConversationMessage.conversation_id == conversation_id,
                                                                  ConversationMessage.seq == seq))).scalars().first()
        if row is None:
            return
        cost = dict(row.cost or {})
        cost["memory"] = {"usd": round(cost_usd, 6), "model": model}
        cost["total_usd"] = round(float(cost.get("total_usd", 0.0)) + cost_usd, 6)
        row.cost = cost


async def run(conversation_id: int, seq: int, messages: list[ModelMessage], *, member_id: int | None,
              mode: Mode = "normal") -> dict[str, Any]:
    items = await memory_store.items(limit=80, member_id=member_id)
    key = model_for("summarizer", mode)
    agent: Agent[None, Changes] = Agent(build_model(key), instructions=PROMPT, output_type=Changes,
                                        model_settings=role("summarizer").settings())
    result = await agent.run(f"## Memory\n{memory_text(items)}\n\n## Latest turn\n{turn_text(messages)}")
    cost = RunCost()
    cost.add_run("memory", key, result.usage, result.new_messages())
    done = await _apply(result.output.changes, conversation_id=conversation_id, member_id=member_id)
    await _bill(conversation_id, seq, cost.total_usd, key)
    return {"changes": done, "cost_usd": round(cost.total_usd, 6), "model": key}


def schedule(conversation_id: int, seq: int, messages: list[ModelMessage], *, member_id: int | None,
             mode: Mode = "normal") -> asyncio.Task | None:
    """Start the step after a turn; a failure is logged and the turn stays as it is."""
    if not settings.studio_auto_memory:
        return None

    async def step() -> None:
        try:
            out = await run(conversation_id, seq, messages, member_id=member_id, mode=mode)
            log.info("auto memory chat %s turn %s: %s", conversation_id, seq, out)
        except Exception as exc:  # noqa: BLE001 - memory is a side effect; the answer is already kept
            log.warning("auto memory failed for chat %s turn %s: %s: %s", conversation_id, seq, type(exc).__name__, exc)

    task = asyncio.create_task(step())
    _tasks.add(task)
    task.add_done_callback(_tasks.discard)
    return task
