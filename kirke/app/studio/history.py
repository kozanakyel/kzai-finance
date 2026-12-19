"""A Studio chat's history as the model sees it, and its compaction.

Claude Code summarises a long session and keeps the newest turns; Studio does the same in a way that
does not depend on the provider (Claude's server-side compaction does not carry over to DeepSeek):

    load        the latest summary (turns 1..upto_seq) and the turns after it, in order
    estimate    a rough token count of what would be sent (characters / 4)
    compact     past settings.studio_compact_at_tokens, summarise everything but the last
                settings.studio_keep_turns turns, together with the previous summary, on the
                summarizer role (Haiku); the summary row keeps its own cost
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from pydantic_ai import Agent
from pydantic_ai.messages import ModelMessage, ModelMessagesTypeAdapter
from pydantic_core import to_json
from sqlalchemy import select

from app.config.settings import settings
from app.infra.db.models import ConversationMessage, ConversationSummary
from app.infra.db.session import session
from app.infra.llm.models import RunCost, build_model, role
from app.shared.text import no_nul
from app.studio.budget import Mode, model_for

SUMMARY_PROMPT = """You summarise the earlier part of a working chat between the owner and Kirke, a behavioural-finance
scientist who reads Bitcoin markets and KZAI's simulated crowd. Write what a colleague needs to carry on: the owner's
questions and requests, what Kirke found (every figure with its evidence id, e.g. E12), the charts and files made,
decisions and open threads. Plain prose and short bullets, at most 400 words. Keep the language the chat used."""


@dataclass
class History:
    messages: list[ModelMessage]
    summary: str | None
    summary_upto: int
    last_seq: int


async def load(conversation_id: int) -> History:
    async with session() as db:
        summary = (await db.scalars(select(ConversationSummary).where(ConversationSummary.conversation_id == conversation_id)
                                    .order_by(ConversationSummary.upto_seq.desc()).limit(1))).first()
        upto = summary.upto_seq if summary else 0
        turns = (await db.execute(select(ConversationMessage.seq, ConversationMessage.messages)
                                  .where(ConversationMessage.conversation_id == conversation_id, ConversationMessage.seq > upto)
                                  .order_by(ConversationMessage.seq))).all()
        last = max([t[0] for t in turns], default=upto)
    from app.studio.recall import trim     # old tool results go in short; the database keeps them whole

    messages = trim([ModelMessagesTypeAdapter.validate_python(turn) for _, turn in turns])
    return History(messages, summary.text if summary else None, upto, last)


def estimate_tokens(messages: list[ModelMessage], summary: str | None = None) -> int:
    return (len(to_json(messages)) + len(summary or "")) // 4


def transcript(messages: list[ModelMessage]) -> str:
    """The turns as plain text for the summariser: what was said and what the tools returned (cut short)."""
    lines: list[str] = []
    for message in messages:
        for part in message.parts:
            kind = getattr(part, "part_kind", "")
            if kind == "user-prompt":
                lines.append(f"OWNER: {part.content if isinstance(part.content, str) else '[media]'}")
            elif kind == "text":
                lines.append(f"KIRKE: {part.content}")
            elif kind == "tool-call":
                lines.append(f"TOOL CALL {part.tool_name}: {str(part.args)[:300]}")
            elif kind == "tool-return":
                lines.append(f"TOOL RESULT {part.tool_name}: {str(part.content)[:800]}")
    return "\n".join(lines)


async def compact(conversation_id: int, mode: Mode = "normal", *, keep_turns: int | None = None,
                  force: bool = False) -> dict[str, Any] | None:
    """Summarise the old turns when the history is past the threshold (or ``force``); returns what was done."""
    keep = settings.studio_keep_turns if keep_turns is None else keep_turns
    history = await load(conversation_id)
    if not force and estimate_tokens(history.messages, history.summary) < settings.studio_compact_at_tokens:
        return None
    upto = history.last_seq - keep
    if upto <= history.summary_upto:
        return None
    async with session() as db:
        turns = (await db.execute(select(ConversationMessage.messages)
                                  .where(ConversationMessage.conversation_id == conversation_id,
                                         ConversationMessage.seq > history.summary_upto, ConversationMessage.seq <= upto)
                                  .order_by(ConversationMessage.seq))).scalars().all()
    old = [m for turn in turns for m in ModelMessagesTypeAdapter.validate_python(turn)]
    text = (f"Summary so far (turns 1 to {history.summary_upto}):\n{history.summary}\n\n" if history.summary else "") + \
        f"Turns {history.summary_upto + 1} to {upto}:\n{transcript(old)}"
    key = model_for("summarizer", mode)
    agent: Agent[None, str] = Agent(build_model(key), instructions=SUMMARY_PROMPT, output_type=str,
                                    model_settings=role("summarizer").settings())
    result = await agent.run(text[:400_000])
    cost = RunCost()
    cost.add_run("summarizer", key, result.usage, result.new_messages())
    async with session() as db:
        db.add(ConversationSummary(conversation_id=conversation_id, upto_seq=upto, text=no_nul(result.output.strip()), cost=cost.as_dict()))
    return {"upto_seq": upto, "cost_usd": cost.total_usd, "model": key}
