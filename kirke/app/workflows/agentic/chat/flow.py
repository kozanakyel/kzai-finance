"""One turn of the owner's chat with Kirke (``main.py chat``, ``main.py playground``).

    chat_state   the RunState of a conversation: its run row (kind chat) holds the evidence and the
                 bill; created on the first turn, reused after. Each turn starts with a fresh budget
                 (CHAT_COST_CAP_USD) and the facts kept in memory
    chat_turn    load the history, run the chat agent on the owner's message, store the turn's new
                 messages and its cost; returns the reply

The owner only: nothing here is served by kirke-api, which has no model keys by design. One
Langfuse session per conversation (``kirke-chat-<id>``), one trace per turn.
"""
from __future__ import annotations

from datetime import timedelta
from typing import Any

from app.agents.registry import build_agent, model_key, usage_limits
from app.config.settings import settings
from app.conversation import store
from app.conversation.memory import memories
from app.evidence.log import EvidenceLog
from app.infra.db.models import Run
from app.infra.db.session import session
from app.infra.llm.models import run_totals
from app.infra.storage.base import report_storage
from app.infra.tracing import flush, instrument_agents, trace, trace_attributes
from app.kzai.days import load_days, sync_days
from app.runtime.state import RunState, current_run
from app.shared.clock import today, utcnow
from app.workflows.agentic.common import open_run

AGENT = "chat"


async def chat_state(conversation_id: int | None = None, *, agent: str = AGENT, store_=None) -> RunState:
    """The state for the next turn of ``conversation_id``, or of a new conversation when it is None."""
    if conversation_id is None:
        state = await open_run("chat", window_start=today() - timedelta(days=6), window_end=today(),
                               cost_cap_usd=settings.chat_cost_cap_usd, store=store_)
        state.conversation_id = await store.create(agent=agent, run_id=state.run_id)
    else:
        chat = await store.get(conversation_id)
        run_id = chat["run_id"]
        if run_id is None:
            state = await open_run("chat", window_start=today() - timedelta(days=6), window_end=today(),
                                   cost_cap_usd=settings.chat_cost_cap_usd, store=store_)
            await store.set_run(conversation_id, state.run_id)
        else:
            state = RunState(run_id=run_id, kind="chat", today=today(), window_start=today() - timedelta(days=6),
                             window_end=today(), log=EvidenceLog(run_id), store=store_ or report_storage(),
                             cost_cap_usd=settings.chat_cost_cap_usd)
            try:
                await sync_days()
            except Exception as exc:  # noqa: BLE001 - the stored days still serve
                state.notes.append(f"KZAI days could not be brought up to date: {type(exc).__name__}: {exc}")
            state.days = await load_days()
        state.conversation_id = conversation_id
    state.memory = await memories()
    return state


def turn_text(state: RunState, message: str) -> str:
    stored = state.stored_days
    return "\n".join([message, "", f"(Today is {state.today} UTC. KZAI's stored days run from "
                                    f"{stored[0] if stored else 'none'} to {stored[-1] if stored else 'none'}. "
                                    f"This turn may spend ${state.cost_cap_usd:.2f}.)"])


async def _bill(state: RunState, turn_cost: dict[str, Any]) -> None:
    async with session() as db:
        row = await db.get(Run, state.run_id)
        before = row.cost or {}
        row.cost = {"turns": int(before.get("turns", 0)) + 1,
                    "total_usd": round(float(before.get("total_usd", 0.0)) + turn_cost["total_usd"], 6)}
        row.status = "chat"
        row.finished_at = utcnow()


async def chat_turn(message: str, conversation_id: int | None = None, *, agent: str = AGENT, store_=None) -> dict[str, Any]:
    """One owner message in, one reply out. Returns the conversation id, the turn number, the reply and its cost."""
    state = await chat_state(conversation_id, agent=agent, store_=store_)
    history = await store.load_messages(state.conversation_id)
    token = current_run.set(state)
    instrument_agents()
    try:
        with trace_attributes(session_id=f"kirke-chat-{state.conversation_id}", tags=["chat", "kirke"],
                              metadata={"run_id": state.run_id, "conversation_id": state.conversation_id}):
            async with trace(f"chat {state.conversation_id} turn", run_type="agent", inputs={"message": message}) as span:
                result = await build_agent(agent).run(turn_text(state, message), deps=state, message_history=history,
                                                      usage_limits=usage_limits(agent),
                                                      conversation_id=f"kirke-chat-{state.conversation_id}")
                key = model_key(agent)
                usd = state.cost.add_run(agent, key, result.usage)
                span.add_metadata(run_totals(key, result.usage, usd))
                span.set(outputs={"reply": result.output})
        cost = state.cost.as_dict()
        seq = await store.append(state.conversation_id, result.new_messages(), cost=cost, title=message)
        await _bill(state, cost)
        return {"conversation_id": state.conversation_id, "turn": seq, "reply": result.output,
                "cost_usd": cost["total_usd"], "notes": list(state.notes)}
    finally:
        current_run.reset(token)
        flush()
