"""Kirke Studio with guests: the waitlist stores a request, the owner is mailed, approval opens the door and
welcomes the guest; each member sees only their own chats, memory and research; a guest's one-time trial stops
the chat and mails the owner once; only the owner sees the Members panel. Scripted models, no paid call."""
from __future__ import annotations

import httpx
import pytest
from pydantic_ai.messages import ModelResponse, TextPart

from app.agents.registry import build_agent
from app.api.main import app as api_app
from app.config.settings import settings
from app.infra.db.models import Conversation, ConversationMessage
from app.infra.db.session import session
from app.studio import access, auth, budget, invites, members, memory, sources
from tests.test_studio import clean, client, scripted, sse_events, studio, user_message  # noqa: F401 - fixtures

OWNER = "owner@example.com"
GUEST = "guest@example.com"


@pytest.fixture
def signed_in(monkeypatch, studio):
    """Logins by header: X-Test-Email stands in for a verified Access token."""
    monkeypatch.setattr(settings, "studio_dev_no_auth", False)
    monkeypatch.setattr(settings, "studio_owner_email", OWNER)

    async def verify(token: str) -> str:
        return token.lower()

    monkeypatch.setattr(auth, "verify_token", verify)
    return lambda email: {"Cf-Access-Jwt-Assertion": email}


@pytest.fixture
def outbox(monkeypatch):
    sent: list[tuple[str, str]] = []

    async def owner_mail(mail, tag):
        sent.append(("owner", mail["subject"]))
        return "id"

    async def send(to, mail, tag):
        sent.append((to, mail["subject"]))
        return True

    synced: list[tuple[str, bool]] = []

    async def sync(email, *, allow):
        synced.append((email, allow))
        return True

    monkeypatch.setattr(invites, "mail_owner", owner_mail)
    monkeypatch.setattr(invites, "_send", send)
    monkeypatch.setattr(access, "sync", sync)
    return {"mail": sent, "access": synced}


def answer(text_: str):
    return scripted(lambda messages, info: ModelResponse(parts=[TextPart(text_)]))


async def test_waitlist_request_goes_to_the_owner_and_approval_opens_the_door(clean, signed_in, outbox, monkeypatch):
    monkeypatch.setattr(settings, "kirke_api_key", "test-key")
    key = {"Authorization": "Bearer test-key"}
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=api_app), base_url="http://kirke-api") as api:
        assert (await api.post("/studio/waitlist", json={"email": GUEST})).status_code == 401
        first = await api.post("/studio/waitlist", json={"email": " Guest@Example.com ", "note": "I trade BTC"}, headers=key)
        again = await api.post("/studio/waitlist", json={"email": GUEST}, headers=key)
        bad = await api.post("/studio/waitlist", json={"email": "not an email"}, headers=key)
    assert first.json() == {"status": "received"} and again.json() == {"status": "pending"} and bad.status_code == 422

    async with client() as c:
        assert (await c.get("/api/status", headers=signed_in(GUEST))).status_code == 403     # pending: not in yet
        assert (await invites.run_if_due())["requests"] == 1
        assert ("owner", f"Kirke Studio: {GUEST} asks for a seat") in outbox["mail"]
        assert (GUEST, "Kirke Studio: your request is in") in outbox["mail"]
        assert (await invites.run_if_due())["requests"] == 0                                 # mailed once

        listed = (await c.get("/api/members", headers=signed_in(OWNER))).json()
        guest = next(m for m in listed if m["email"] == GUEST)
        assert guest["status"] == "pending" and guest["note"] == "I trade BTC"
        assert (await c.get("/api/members", headers=signed_in(GUEST))).status_code == 403

        done = (await c.post(f"/api/members/{guest['id']}/approve", headers=signed_in(OWNER))).json()
        assert done["status"] == "active" and done["budget_usd"] == settings.studio_guest_budget_usd and done["welcomed"]
        assert outbox["access"] == [(GUEST, True)] and (GUEST, "Your seat at Kirke Studio") in outbox["mail"]
        status = (await c.get("/api/status", headers=signed_in(GUEST))).json()
        assert status["role"] == "guest" and status["budget"]["scope"] == "trial" and status["budget"]["mode"] == "normal"

        await c.post(f"/api/members/{guest['id']}/revoke", headers=signed_in(OWNER))
        assert outbox["access"][-1] == (GUEST, False)
        assert (await c.get("/api/status", headers=signed_in(GUEST))).status_code == 403


async def test_each_member_sees_only_their_own_chats_memory_and_research(clean, signed_in, outbox):
    guest = await members.add(GUEST)
    seen: list[str] = []

    def script(messages, info):
        seen.append(info.instructions or "")
        return ModelResponse(parts=[TextPart("ok")])

    with build_agent("kirke").override(model=scripted(script)):
        async with client() as c:
            owner_chat = (await c.post("/api/conversations", json={}, headers=signed_in(OWNER))).json()["id"]
            await c.post("/api/memory", json={"text": "Ugur prefers Turkish replies", "kind": "preference"}, headers=signed_in(OWNER))
            guest_chat = (await c.post("/api/conversations", json={}, headers=signed_in(GUEST))).json()["id"]
            r = await c.post(f"/api/chat/{guest_chat}", json=user_message("Why did BTC fall?"), headers=signed_in(GUEST))
            assert r.status_code == 200, r.text

            assert [x["id"] for x in (await c.get("/api/conversations", headers=signed_in(GUEST))).json()] == [guest_chat]
            assert [x["id"] for x in (await c.get("/api/conversations", headers=signed_in(OWNER))).json()] == [owner_chat]
            assert (await c.get(f"/api/conversations/{owner_chat}/messages", headers=signed_in(GUEST))).status_code == 404
            assert (await c.delete(f"/api/conversations/{owner_chat}", headers=signed_in(GUEST))).status_code == 404
            assert (await c.get("/api/memory", headers=signed_in(GUEST))).json() == []
            owner_item = (await c.get("/api/memory", headers=signed_in(OWNER))).json()[0]["id"]
            assert (await c.delete(f"/api/memory/{owner_item}", headers=signed_in(GUEST))).status_code == 404

    instructions = seen[-1]
    assert "Ugur prefers Turkish" not in instructions and "A guest" in instructions and "Trial budget" in instructions

    a = await sources.save("Herding in crypto markets, a survey", title="survey", member_id=guest.id)
    await sources.note("herding", "Stephan et al. (2025)", source_ids=[a["id"]], member_id=guest.id)
    owner = await members.ensure_owner()
    assert await sources.search("herding", member_id=owner.id) == [] and await sources.recall("herding", member_id=owner.id) == []
    assert await sources.get(a["id"], member_id=owner.id) is None
    assert [s["source"] for s in await sources.search("herding", member_id=guest.id)] == [a["id"]]
    assert await memory.search("Turkish", member_id=guest.id) == []


async def test_a_used_up_trial_stops_the_chat_and_mails_the_owner_once(clean, signed_in, outbox):
    guest = await members.add(GUEST, budget_usd=1.0)
    with build_agent("kirke").override(model=answer("ok")):
        async with client() as c:
            chat = (await c.post("/api/conversations", json={}, headers=signed_in(GUEST))).json()["id"]
            async with session() as db:
                db.add(ConversationMessage(conversation_id=chat, seq=1, messages=[], cost={"total_usd": 1.02}))
            first = await c.post(f"/api/chat/{chat}", json=user_message("More?"), headers=signed_in(GUEST))
            second = await c.post(f"/api/chat/{chat}", json=user_message("More?", "u2"), headers=signed_in(GUEST))
            assert first.status_code == 402 and second.status_code == 402 and "trial is used up" in first.json()["detail"]
            assert [m for m in outbox["mail"] if m[0] == "owner"] == [("owner", f"Kirke Studio: {GUEST} used their trial")]

            # The owner's month does not carry the guest's dollars; raising the trial lets the guest go on.
            assert (await budget.current()).spent["chat"] == 0.0
            await c.patch(f"/api/members/{guest.id}", json={"budget_usd": 3.0}, headers=signed_in(OWNER))
            third = await c.post(f"/api/chat/{chat}", json=user_message("More?", "u3"), headers=signed_in(GUEST))
            assert third.status_code == 200, third.text
            data = next(e for e in sse_events(third.text) if e["type"] == "data-turn")["data"]
            assert data["budget"]["scope"] == "trial" and data["budget"]["budget_usd"] == 3.0


def test_guest_budget_modes_skip_the_after_budget_chain():
    assert budget.mode_for(4.0, 5.0, guest=True) == "eco"
    assert budget.mode_for(4.9, 5.0, guest=True) == "eco"           # no deepseek for a guest
    assert budget.mode_for(5.0, 5.0, guest=True) == "stop"
    assert budget.mode_for(19.5, 20.0) == "deepseek"


async def test_old_studio_rows_become_the_owners(clean, monkeypatch):
    monkeypatch.setattr(settings, "studio_owner_email", OWNER)
    async with session() as db:
        db.add(Conversation(agent="kirke", title="before members"))
    await memory.remember("an old item")
    owner = await members.ensure_owner()
    assert [c["id"] for c in await __import__("app.conversation.store", fromlist=["x"]).conversations(member_id=owner.id)]
    assert [m["text"] for m in await memory.items(member_id=owner.id)] == ["an old item"]
