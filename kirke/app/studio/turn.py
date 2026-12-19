"""One Studio turn: the state before the model runs, and the bookkeeping after.

    new_conversation  a conversations row (agent kirke, the member's) and its run row (kind studio): evidence and bill
    prepare           the member's budget and mode (the owner's month, a guest's trial), the model for it, a fresh
                      RunState for this turn (turn cap from the budget), the history after the latest summary,
                      the member's memory index
    finish            store the turn's new messages with its cost, add it to the run's bill, start the
                      automatic memory step (autosave.py) in the background, compact the history when it has
                      grown past the threshold

The model run itself happens in app/studio/app.py, streamed to the browser.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta
from typing import Any

from app.config.settings import settings
from app.conversation import store
from app.evidence.log import EvidenceLog
from app.infra.db.models import Run
from app.infra.db.session import session
from app.infra.llm.models import build_model
from app.infra.storage.base import report_storage
from app.kzai.days import load_days, sync_days
from app.runtime.state import RunState
from app.shared.clock import today, utcnow
from app.studio import autosave, snapshot
from app.studio import budget as budget_mod
from app.studio import history as history_mod
from app.studio import memory as memory_store
from app.studio.members import Member, current_id, ensure_owner
from app.workflows.agentic.common import open_run

AGENT = "kirke"


async def new_conversation(title: str | None = None, *, member: Member | None = None, store_=None) -> int:
    member = member or await ensure_owner()          # a chat without a member (CLI, tests) is the owner's
    state = await open_run("studio", window_start=today() - timedelta(days=6), window_end=today(),
                           cost_cap_usd=settings.studio_turn_cap_usd, store=store_)
    return await store.create(agent=AGENT, title=title, run_id=state.run_id, member_id=member.id if member else None)


@dataclass
class Prepared:
    state: RunState
    history: list[Any]
    mode: budget_mod.Mode
    model_key: str
    member_id: int | None = None

    @property
    def model(self):
        return build_model(self.model_key)


async def prepare(conversation_id: int, *, member: Member | None = None, store_=None, sync: bool = True) -> Prepared:
    chat = await store.get(conversation_id)
    current = await budget_mod.current(member)
    member_id = member.id if member else chat.get("member_id")
    current_id.set(member_id)           # this turn's tools read and write only this member's memory and sources
    run_id = chat["run_id"]
    if run_id is None:
        opened = await open_run("studio", window_start=today() - timedelta(days=6), window_end=today(),
                                cost_cap_usd=settings.studio_turn_cap_usd, store=store_)
        run_id = opened.run_id
        await store.set_run(conversation_id, run_id)
    state = RunState(run_id=run_id, kind="studio", today=today(), window_start=today() - timedelta(days=6),
                     window_end=today(), log=EvidenceLog(run_id), store=store_ or report_storage(),
                     cost_cap_usd=current.turn_cap_usd)
    if sync:
        try:
            await sync_days()
        except Exception as exc:  # noqa: BLE001 - the stored days still serve
            state.notes.append(f"KZAI days could not be brought up to date: {type(exc).__name__}: {exc}")
    state.days = await load_days()
    state.conversation_id = conversation_id
    hist = await history_mod.load(conversation_id)
    state._chart_seq = (hist.last_seq + 1) * 20       # chart ids stay unique across the turns of one run
    state.studio = {"mode": current.mode, "desk_model": None, "budget": current.as_dict(), "turn": hist.last_seq + 1,
                    "member": member.as_dict() if member else None,
                    "memory_index": await memory_store.index_items(member_id=member_id),
                    "memory_total": await memory_store.count(member_id=member_id),
                    "summary": hist.summary, "summary_upto": hist.summary_upto,
                    "market": await snapshot.market_line()}
    return Prepared(state, hist.messages, current.mode, budget_mod.model_for("studio", current.mode), member_id)


async def finish(prepared: Prepared, new_messages: list[Any], usage: Any, *, title: str | None = None,
                 activity: dict[str, Any] | None = None) -> dict[str, Any]:
    state = prepared.state
    state.cost.add_run(AGENT, prepared.model_key, usage, new_messages)
    cost = state.cost.as_dict()
    cost["mode"] = prepared.mode
    if activity:
        cost["activity"] = activity     # per agent: model, requests, tools, tokens, dollars, seconds
    seq = await store.append(state.conversation_id, new_messages, cost=cost, title=title)  # type: ignore[arg-type]
    async with session() as db:
        row = await db.get(Run, state.run_id)
        before = row.cost or {}
        row.cost = {"turns": int(before.get("turns", 0)) + 1,
                    "total_usd": round(float(before.get("total_usd", 0.0)) + cost["total_usd"], 6)}
        row.status = "studio"
        row.finished_at = utcnow()
    autosave.schedule(state.conversation_id, seq, new_messages, member_id=prepared.member_id, mode=prepared.mode)
    compacted = None
    try:
        compacted = await history_mod.compact(state.conversation_id, prepared.mode)  # type: ignore[arg-type]
    except Exception as exc:  # noqa: BLE001 - the turn is kept; the next turn tries again
        state.notes.append(f"compaction failed: {type(exc).__name__}: {exc}")
    return {"conversation_id": state.conversation_id, "turn": seq, "cost_usd": cost["total_usd"], "model": prepared.model_key,
            "mode": prepared.mode, "compacted": compacted, "notes": list(state.notes), "activity": activity}
