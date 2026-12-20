"""Kirke Studio's scope gate: Jev reads each message first; a message outside the scope gets a fixed
answer in the member's language, kept in the chat, with no Kirke run; a message inside it, or one Jev
could not read, goes to Kirke. Scripted models, no paid call."""
from __future__ import annotations

from pydantic_ai.messages import ModelResponse, TextPart, ToolCallPart
from pydantic_ai.models.function import AgentInfo, FunctionModel
from sqlalchemy import text

from app.agents.registry import build_agent
from app.config.settings import settings
from app.infra.db.session import session
from app.studio import scope

from tests.test_studio import clean, client, scripted, sse_events, studio, user_message  # noqa: F401 - fixtures


def jev(in_scope: str, language: str, seen: list[str] | None = None) -> FunctionModel:
    """Jev's typed answer, as the structured-output tool call pydantic-ai reads."""

    def answer(messages, info: AgentInfo) -> ModelResponse:
        if seen is not None:
            seen.append(str(messages[-1].parts[-1].content))
        return ModelResponse(parts=[ToolCallPart(info.output_tools[0].name, {"in_scope": in_scope, "language": language})])

    return FunctionModel(answer)


def kirke_answers(calls: list[int]) -> FunctionModel:
    def script(messages, info):
        calls.append(1)
        return ModelResponse(parts=[TextPart("Kirke's answer")])

    return scripted(script)


def _text(events: list[dict]) -> str:
    return "".join(e.get("delta", "") for e in events if e["type"] == "text-delta")


async def test_off_topic_gets_the_fixed_answer_in_the_members_language(studio, clean, monkeypatch):
    monkeypatch.setattr(settings, "studio_scope_guard", "all")
    calls: list[int] = []
    with build_agent("scope").override(model=jev("no", "tr")), build_agent("kirke").override(model=kirke_answers(calls)):
        async with client() as c:
            chat_id = (await c.post("/api/conversations", json={})).json()["id"]
            r = await c.post(f"/api/chat/{chat_id}", json=user_message("Ödevim için bir Java bağlı liste yazar mısın?"))
            assert r.status_code == 200, r.text
            events = sse_events(r.text)
            ui = (await c.get(f"/api/conversations/{chat_id}/messages")).json()
    assert calls == []                                              # Kirke never ran
    assert _text(events) == scope.REFUSALS["tr"]
    done = next(e for e in events if e["type"] == "data-turn")["data"]
    assert done["turn"] == 1 and done["scope"]["in_scope"] == "no" and done["scope"]["language"] == "tr"
    assert [m["role"] for m in ui] == ["user", "assistant"]          # kept in the chat like any turn
    async with session() as db:
        cost = (await db.scalars(text("SELECT cost FROM conversation_messages"))).one()
    assert cost["scope"]["in_scope"] == "no" and cost["total_usd"] < 0.001


async def test_market_questions_and_follow_ups_reach_kirke(studio, clean, monkeypatch):
    monkeypatch.setattr(settings, "studio_scope_guard", "all")
    calls: list[int] = []
    seen: list[str] = []
    with build_agent("scope").override(model=jev("yes", "en", seen)), build_agent("kirke").override(model=kirke_answers(calls)):
        async with client() as c:
            chat_id = (await c.post("/api/conversations", json={})).json()["id"]
            r1 = await c.post(f"/api/chat/{chat_id}", json=user_message("Who sold on the worst day?"))
            r2 = await c.post(f"/api/chat/{chat_id}", json=user_message("plot it", "u2"))
    assert calls == [1, 1] and "Kirke's answer" in _text(sse_events(r1.text)) + _text(sse_events(r2.text))
    assert "Who sold on the worst day?" in seen[1] and "plot it" in seen[1]   # the follow-up is read with its context


async def test_the_gate_lets_a_message_through_when_jev_fails_or_is_unsure(studio, clean, monkeypatch):
    monkeypatch.setattr(settings, "studio_scope_guard", "all")

    def broken(messages, info):
        raise RuntimeError("openrouter down")

    with build_agent("scope").override(model=FunctionModel(broken)):
        reading = await scope.check("Write my essay")
    assert reading == {"ok": False, "reject": False, "error": reading["error"]}

    monkeypatch.setattr(settings, "studio_scope_reject_at", 1.01)     # no pick is that sure: nothing is turned away
    with build_agent("scope").override(model=jev("no", "en")):
        assert (await scope.check("Write my essay"))["reject"] is False


def test_who_passes_the_gate(monkeypatch):
    class M:
        def __init__(self, role):
            self.role = role

    monkeypatch.setattr(settings, "studio_scope_guard", "guests")
    assert scope.gated(M("guest")) and not scope.gated(M("owner"))
    monkeypatch.setattr(settings, "studio_scope_guard", "off")
    assert not scope.gated(M("guest"))
    assert scope.refusal("xx") == scope.REFUSALS["en"] and scope.refusal("other") == scope.REFUSALS["en"]
