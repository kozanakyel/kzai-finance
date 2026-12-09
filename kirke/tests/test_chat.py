"""The owner's chat: turns are kept and come back as history, memory reaches the instructions, the
desks are bounded per turn, and a full report becomes a question. A scripted model; no paid call."""
from __future__ import annotations

from datetime import timedelta

import pytest
from pydantic_ai.messages import ModelRequest, ModelResponse, TextPart, ToolCallPart, UserPromptPart
from pydantic_ai.models.function import AgentInfo, FunctionModel

from app.agents.chat import tools as chat_tools
from app.agents.desks.types import DeskBrief, DeskReport, Finding
from app.agents.registry import build_agent
from app.conversation import memory, store
from app.infra.db.models import Request, Run, Subscriber
from app.infra.db.session import session
from app.infra.storage.memory import MemoryStore
from app.shared.clock import today
from app.workflows.agentic import common
from app.workflows.agentic.chat import flow


@pytest.fixture
def no_kzai(monkeypatch):
    async def nothing():
        return None

    async def no_days():
        return []

    for module in (common, flow):
        monkeypatch.setattr(module, "sync_days", nothing)
        monkeypatch.setattr(module, "load_days", no_days)


def _texts(messages) -> list[str]:
    return [p.content for m in messages if isinstance(m, ModelRequest) for p in m.parts if isinstance(p, UserPromptPart)]


async def test_turns_are_kept_and_memory_reaches_the_instructions(no_kzai):
    seen: list[dict] = []

    def script(messages, info: AgentInfo) -> ModelResponse:
        seen.append({"prompts": _texts(messages), "instructions": info.instructions or ""})
        last = messages[-1]
        if any(isinstance(p, UserPromptPart) and "remember" in p.content for p in last.parts):
            return ModelResponse(parts=[ToolCallPart("remember", {"fact": "The owner reads in Turkish."})])
        if any(getattr(p, "tool_name", None) == "remember" for p in last.parts):
            return ModelResponse(parts=[TextPart("Kept as M1.")])
        return ModelResponse(parts=[TextPart(f"turn with {len(_texts(messages))} owner messages")])

    with build_agent("chat").override(model=FunctionModel(script)):
        first = await flow.chat_turn("Please remember that I read in Turkish.", store_=MemoryStore())
        second = await flow.chat_turn("And now?", first["conversation_id"], store_=MemoryStore())

    assert first["reply"] == "Kept as M1." and first["turn"] == 1
    assert second["turn"] == 2 and second["reply"] == "turn with 2 owner messages"
    assert "Please remember" in seen[-1]["prompts"][0]                # the first turn came back as history
    assert "The owner reads in Turkish." in seen[-1]["instructions"]  # memory in the per-run instructions
    assert await memory.memories() == [{"id": 1, "text": "The owner reads in Turkish."}]
    assert len(await store.load_messages(first["conversation_id"])) == 6  # 2 requests + 2 responses, then 1 + 1
    chat = await store.get(first["conversation_id"])
    async with session() as db:
        run = await db.get(Run, chat["run_id"])
    assert run.kind == "chat" and run.status == "chat" and run.cost["turns"] == 2
    assert chat["title"].startswith("Please remember")
    assert await memory.forget(1) and await memory.memories() == []


async def test_chat_desks_are_bounded_per_turn(run_state, ctx, monkeypatch):
    asked: list[DeskBrief] = []

    async def fake_desk(state, brief):
        asked.append(brief)
        return DeskReport(desk=brief.desk, reading="ok", findings=[
            Finding(statement="x", as_of=str(today()), evidence=["E1"])], gaps=[])

    monkeypatch.setattr(chat_tools, "run_desk", fake_desk)
    window = {"window_start": today() - timedelta(days=6), "window_end": today()}

    def brief(desk: str, calls: int = 12) -> DeskBrief:
        return DeskBrief(desk=desk, objective="o", questions=["q"], max_tool_calls=calls, **window)

    too_many = await chat_tools.ask_desks(ctx, [brief(d) for d in ("crowd", "flows", "macro", "news")])
    assert too_many["ok"] is False
    done = await chat_tools.ask_desks(ctx, [brief("crowd"), brief("flows")])
    assert done["ok"] and len(done["reports"]) == 2
    assert all(b.max_tool_calls == chat_tools.MAX_DESK_TOOL_CALLS for b in asked)
    await chat_tools.ask_desks(ctx, [brief("macro")])
    third = await chat_tools.ask_desks(ctx, [brief("news")])
    assert third["ok"] is False and "twice" in third["error"]


async def test_draft_report_files_an_owner_question(ctx, monkeypatch):
    from app.config.settings import settings

    monkeypatch.setattr(settings, "digest_to", "owner@example.com")
    done = await chat_tools.draft_report(ctx, "Is this capitulation?")
    assert done["ok"] and done["command"] == f"python main.py answer {done['request']}"
    async with session() as db:
        request = await db.get(Request, done["request"])
        status, question, owner = request.status, request.question, request.subscriber_id
        await db.delete(request)                      # the question tests count what is received
        await db.delete(await db.get(Subscriber, owner))
    assert status == "received" and question == "Is this capitulation?"


def test_recent_turns_cut_at_an_owner_message():
    def turn(i: int):
        return [ModelRequest(parts=[UserPromptPart(f"m{i}")]), ModelResponse(parts=[TextPart(f"r{i}")])]

    messages = [m for i in range(30) for m in turn(i)]
    kept = chat_tools.recent_turns(messages)
    assert len(kept) <= chat_tools.KEEP_MESSAGES
    assert isinstance(kept[0], ModelRequest) and kept[0].parts[0].content == "m10"
    assert chat_tools.recent_turns(messages[:4]) == messages[:4]
