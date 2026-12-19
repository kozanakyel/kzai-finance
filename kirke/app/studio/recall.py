"""Keep a long Studio chat light: old tool results go in short, and Kirke reads the full one only when it needs it.

Every turn the model is sent the whole chat again. A desk report or a 60-day table from turn 2 is still in
turn 9's request, and that is where most of a long chat's tokens went. So, when the history is loaded:

    trim          tool results of earlier turns longer than LIMIT characters become their opening lines plus a
                  note with the call id; the newest KEEP_TURNS turns stay whole. The database keeps everything.
    tool_result   Kirke's tool: the full result of an earlier call, by its call id.
    evidence      Kirke's tool: evidence rows of this chat by id (E12) or by words in what they hold.

The trimming is done on the messages the provider is sent, not on what is stored, so it is the same for
Claude, Haiku and DeepSeek, and nothing is lost.
"""
from __future__ import annotations

import json
import re
from dataclasses import replace
from typing import Any

from pydantic_ai.messages import ModelMessage, ModelRequest, ToolReturnPart
from pydantic_core import to_json
from sqlalchemy import Text, cast, select

from app.infra.db.models import ConversationMessage, Evidence
from app.infra.db.session import session
from app.tools.base import Ctx

LIMIT = 1_200        # characters a tool result of an earlier turn may keep
HEAD = 600           # characters shown of a trimmed result
KEEP_TURNS = 1       # the newest turns sent whole
NEVER_TRIM = {"tool_result", "evidence", "remember", "forget", "load_capability"}


def _text(content: Any) -> str:
    return content if isinstance(content, str) else to_json(content).decode()


def trim(turns: list[list[ModelMessage]], *, keep_turns: int = KEEP_TURNS, limit: int = LIMIT) -> list[ModelMessage]:
    """The turns flattened, with long tool results of all but the newest ``keep_turns`` turns cut short."""
    out: list[ModelMessage] = []
    old = len(turns) - keep_turns
    for i, turn in enumerate(turns):
        for message in turn:
            if i >= old or not isinstance(message, ModelRequest):
                out.append(message)
                continue
            parts = []
            for part in message.parts:
                if isinstance(part, ToolReturnPart) and part.tool_name not in NEVER_TRIM:
                    text = _text(part.content)
                    if len(text) > limit:
                        cut = text[:HEAD].rsplit(" ", 1)[0]
                        part = replace(part, content=(
                            f"{cut} …\n[Earlier result, cut to {HEAD} of {len(text):,} characters. Figures cited above "
                            f"keep their evidence ids. Full result: tool_result(\"{part.tool_call_id}\").]"))
                parts.append(part)
            out.append(replace(message, parts=parts))
    return out


async def _turns(conversation_id: int) -> list[Any]:
    async with session() as db:
        return list((await db.execute(select(ConversationMessage.messages)
                                      .where(ConversationMessage.conversation_id == conversation_id)
                                      .order_by(ConversationMessage.seq))).scalars())


async def tool_result(ctx: Ctx, call_id: str, find: str | None = None) -> dict[str, Any]:
    """Read the full result of an earlier tool call in this chat, by the call id a trimmed result names.

    find: optional words; only the lines that contain them come back (use it for a long table)."""
    conversation_id = getattr(ctx.deps, "conversation_id", None)
    if conversation_id is None:
        return {"ok": False, "error": "no chat"}
    for turn in await _turns(conversation_id):
        for message in turn or []:
            for part in message.get("parts", []):
                if part.get("part_kind") == "tool-return" and part.get("tool_call_id") == call_id:
                    text = _text(part.get("content"))
                    if find:
                        words = [w.lower() for w in find.split()]
                        lines = [ln for ln in re.split(r"(?<=[,}\]])\s*|\n", text) if all(w in ln.lower() for w in words)]
                        return {"ok": True, "tool": part.get("tool_name"), "lines": lines[:60], "matched": len(lines)}
                    return {"ok": True, "tool": part.get("tool_name"), "content": text[:40_000],
                            "cut": len(text) > 40_000}
    return {"ok": False, "error": f"no tool call {call_id} in this chat"}


def _row(e: Evidence, chars: int = 1_500) -> dict[str, Any]:
    payload = json.dumps(e.payload, ensure_ascii=False, default=str)
    return {"id": f"E{e.id}", "source": e.source, "kind": e.kind, "url": e.url,
            "retrieved_at": e.retrieved_at.isoformat() if e.retrieved_at else None,
            "data": payload[:chars] + (" …" if len(payload) > chars else "")}


async def evidence_rows(run_id: int, ids: list[int] | None = None, query: str | None = None,
                        limit: int = 10, chars: int = 1_500) -> list[dict[str, Any]]:
    stmt = select(Evidence).where(Evidence.run_id == run_id)
    if ids:
        stmt = stmt.where(Evidence.id.in_(ids))
    if query:
        for word in query.split()[:6]:
            like = f"%{word}%"
            stmt = stmt.where((Evidence.source.ilike(like)) | (Evidence.kind.ilike(like)) | (cast(Evidence.payload, Text).ilike(like)))
    async with session() as db:
        rows = (await db.scalars(stmt.order_by(Evidence.id.desc()).limit(limit))).all()
    return [_row(r, chars) for r in rows]


async def evidence(ctx: Ctx, ids: list[str] | None = None, query: str | None = None) -> dict[str, Any]:
    """Look up the evidence this chat has gathered: by id (["E12", "E15"]) or by words in its source or data
    ("funding binance"). Use it to check a figure from an earlier turn instead of fetching it again."""
    run_id = getattr(ctx.deps, "run_id", None)
    if run_id is None:
        return {"ok": False, "error": "no run"}
    numbers = [int(m) for i in ids or [] for m in re.findall(r"\d+", str(i))]
    if not numbers and not query:
        return {"ok": False, "error": "give ids or a query"}
    rows = await evidence_rows(run_id, numbers or None, query)
    return {"ok": True, "items": rows, "found": len(rows)}
