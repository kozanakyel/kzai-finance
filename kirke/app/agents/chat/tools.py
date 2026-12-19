"""The chat agent's tools, its per-run instructions and its history trimming.

    ask_desks       up to three desks a call, two calls a turn, short briefs (a chat, not a report)
    remember        keep a short fact across chats (the memories table)
    forget          drop a kept fact by its id (M<id>)
    draft_report    turn the talk into a question the owner can have answered as a full piece
    kept_in_memory  dynamic instructions: the facts kept, read once per turn by the chat flow
    recent_turns    history processor: only the last turns go to the model, cut at a user message
"""
from __future__ import annotations

import asyncio
from typing import Any

from pydantic_ai import RunContext
from pydantic_ai.messages import ModelMessage, ModelRequest, UserPromptPart

from app.agents.desks.pool import merge, report_text
from app.agents.desks.run import run_desk
from app.agents.desks.types import DeskBrief, DeskReport
from app.conversation import memory as memory_store
from app.conversation.memory import memory_text
from app.runtime.state import RunState
from app.tools.base import Ctx, failure

MAX_DESKS_PER_CALL = 3
MAX_DESK_CALLS_PER_TURN = 2
MAX_DESK_TOOL_CALLS = 5
KEEP_MESSAGES = 40


async def ask_desks(ctx: Ctx, briefs: list[DeskBrief], *, tool_cap: int = MAX_DESK_TOOL_CALLS) -> dict[str, Any]:
    """Ask up to three desks at once; each returns a DeskReport with findings and evidence ids. A desk sees only
    its brief. At most two calls in a turn; keep briefs short (a desk gets at most five tool calls here)."""
    state = ctx.deps
    if state.desk_rounds >= MAX_DESK_CALLS_PER_TURN:
        return failure("ask_desks", "You have asked the desks twice this turn. Answer with what you have.")
    if not briefs or len(briefs) > MAX_DESKS_PER_CALL:
        return failure("ask_desks", f"Send one to {MAX_DESKS_PER_CALL} briefs.")
    if len({b.desk for b in briefs}) != len(briefs):
        return failure("ask_desks", "One brief per desk in a call.")
    try:
        state.check_budget()
    except Exception as exc:  # noqa: BLE001 - the budget message goes back to the model
        return failure("ask_desks", str(exc))
    briefs = [b.model_copy(update={"max_tool_calls": min(b.max_tool_calls, tool_cap)}) for b in briefs]
    state.desk_rounds += 1
    results = await asyncio.gather(*(run_desk(state, b) for b in briefs))
    reports = [r for r in results if isinstance(r, DeskReport)]
    for report in reports:
        merge(state, report)
    return {"ok": bool(reports), "reports": [report_text(r) for r in reports],
            "failed": [r for r in results if not isinstance(r, DeskReport)], "spent_usd": round(state.cost.model_usd, 4)}


async def remember(ctx: Ctx, fact: str) -> dict[str, Any]:
    """Keep one short fact the owner asked you to remember across chats (a preference, a standing interest).
    Never keep secrets, keys, addresses or anything about a third person."""
    if not fact.strip():
        return failure("remember", "The fact is empty.")
    memory_id = await memory_store.remember(fact, conversation_id=ctx.deps.conversation_id)
    ctx.deps.memory.append({"id": memory_id, "text": fact.strip()})
    return {"ok": True, "id": f"M{memory_id}"}


async def forget(ctx: Ctx, memory_id: str) -> dict[str, Any]:
    """Drop a kept fact by its id, e.g. 'M3'."""
    try:
        number = int(memory_id.strip().lstrip("Mm"))
    except ValueError:
        return failure("forget", f"{memory_id!r} is not a memory id like M3.")
    if not await memory_store.forget(number):
        return failure("forget", f"M{number} is not kept.")
    ctx.deps.memory[:] = [m for m in ctx.deps.memory if m["id"] != number]
    return {"ok": True, "forgot": f"M{number}"}


async def draft_report(ctx: Ctx, question: str) -> dict[str, Any]:
    """When the owner wants a full written piece, file the question as the owner's own and return the command
    that has the agents answer it. Nothing is written or sent here."""
    from app.intake.questions import owner_question

    try:
        request_id = await owner_question(question)
    except Exception as exc:  # noqa: BLE001 - the model tells the owner what went wrong
        return failure("draft_report", f"{type(exc).__name__}: {exc}")
    return {"ok": True, "request": request_id, "command": f"python main.py answer {request_id}"}


def kept_in_memory(ctx: RunContext[RunState]) -> str:
    return memory_text(ctx.deps.memory)


def recent_turns(messages: list[ModelMessage]) -> list[ModelMessage]:
    """The last ``KEEP_MESSAGES`` messages, starting at a user's message so no tool return loses its call."""
    if len(messages) <= KEEP_MESSAGES:
        return messages
    for start in range(len(messages) - KEEP_MESSAGES, len(messages)):
        message = messages[start]
        if isinstance(message, ModelRequest) and any(isinstance(p, UserPromptPart) for p in message.parts):
            return messages[start:]
    return messages[-1:]
