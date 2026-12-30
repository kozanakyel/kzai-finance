"""Questions left on the site, against the real Postgres: a question is stored and waits for a
person; the guard reads it, the asker is told it arrived, the owner gets one list a day.
The guard and the mailer are stood in for here, so no model is called and no mail leaves;
the one test that asks the real guard is marked ``paid``."""
from __future__ import annotations

from datetime import timedelta

import httpx
import pytest
from sqlalchemy import func, select

from app.intake import guard
from app.api.main import app
from app.config.settings import settings
from app.infra.db.models import Request, Run, Subscriber
from app.infra.db.session import session
from app.intake import questions
from app.workflows.agentic.intake import flow as intake
from app.workflows.deterministic.digest import flow as digest
from app.shared.clock import utcnow
from app.shared.errors import QueueRuleError

READING = {"ok": True, "model": "test", "in_scope": "yes", "kind": "event", "asks_for_advice": "no", "asks_for_forecast": "no",
           "answer_size": "short_mail", "probability": {"in_scope": 0.97, "kind": 0.55}, "unsure": ["kind"]}


class Outbox:
    """Stands in for Resend: keeps what would have been sent."""

    sent: list[dict] = []
    configured = True

    async def send(self, **mail) -> str:
        Outbox.sent.append(mail)
        return "test-message"


@pytest.fixture
def desk(monkeypatch):
    Outbox.sent = []
    monkeypatch.setattr(intake, "ResendService", Outbox)
    monkeypatch.setattr(digest, "ResendService", Outbox)
    monkeypatch.setattr(settings, "questions_per_day", 10_000)
    monkeypatch.setattr(settings, "digest_to", "owner@example.test")
    monkeypatch.setattr(settings, "digest_hour_utc", 0)

    async def read(question: str) -> dict:
        return dict(READING)

    monkeypatch.setattr(intake, "read_question", read)
    return Outbox


async def _close_all() -> None:
    async with session() as db:
        for request in (await db.execute(select(Request).where(Request.status == "received"))).scalars():
            request.status, request.digested_at = "closed", None


async def test_a_question_is_stored_and_waits(desk):
    request = await questions.receive("Asker@Example.test ", "  BTC fell 13% in a week. Did the crowd panic?  ", "en", weekly_opt_in=True)
    assert request.status == "received" and request.scheduled_for is None and request.guard is None
    async with session() as db:
        subscriber = await db.get(Subscriber, request.subscriber_id)
        assert subscriber.email == "asker@example.test" and subscriber.confirmed_at is None and subscriber.weekly_opt_in
        assert not await db.scalar(select(func.count()).select_from(Run).where(Run.request_id == request.id)), "no run is opened"
    with pytest.raises(QueueRuleError, match="open question"):
        await questions.receive("asker@example.test", "And another one, please?", "en")
    for email, question, lang in (("x@example.test", "   ", "en"), ("not-an-address", "A real question?", "en"), ("x@example.test", "A real question?", "de")):
        with pytest.raises(QueueRuleError):
            await questions.receive(email, question, lang)
    await _close_all()


async def test_the_desk_takes_a_set_number_a_day(desk, monkeypatch):
    async with session() as db:
        already = await db.scalar(select(func.count()).select_from(Request).where(Request.status.in_(("received", "closed"))))
    monkeypatch.setattr(settings, "questions_per_day", already + 1)
    await questions.receive("cap-one@example.test", "The last question of the day?", "en")
    with pytest.raises(QueueRuleError, match="for today"):
        await questions.receive("cap-two@example.test", "One question too many?", "en")
    await _close_all()


async def test_the_worker_reads_and_acknowledges_but_answers_nothing(desk, monkeypatch):
    request = await questions.receive("reader-tr@example.test", "Kalabalık bu hafta panikledi mi?", "tr")    # asked in Turkish, answered in English
    assert await intake.handle_received() == {"read": 1, "acknowledged": 1}
    async with session() as db:
        row = await db.get(Request, request.id)
        assert row.status == "received" and row.guard["kind"] == "event" and row.ack_sent_at is not None
        assert not await db.scalar(select(func.count()).select_from(Run).where(Run.request_id == request.id))
    (mail,) = desk.sent
    assert mail["to"] == ["reader-tr@example.test"] and mail["subject"] == "We have your question"
    assert "within two days" in mail["html"] and "Kalabalık bu hafta panikledi mi?" in mail["html"] and "/unsubscribe?token=" in mail["html"]
    assert await intake.handle_received() == {"read": 0, "acknowledged": 0}, "a second round does nothing twice"

    async def cannot(question: str) -> dict:
        return {"ok": False, "error": "the guard is down"}

    monkeypatch.setattr(intake, "read_question", cannot)
    kept = await questions.receive("guard-down@example.test", "Is this question kept when the guard is down?", "en")
    assert await intake.handle_received() == {"read": 0, "acknowledged": 1}
    async with session() as db:
        assert (await db.get(Request, kept.id)).guard is None, "an unread question is tried again next round"
    await _close_all()


async def test_the_owner_gets_one_list_a_day_and_only_when_there_is_something(desk):
    await _close_all()
    assert await digest.send_digest_if_due() == 0, "no new question, no mail"
    first = await questions.receive("list-one@example.test", "How often has the crowd been right?", "en")
    await intake.handle_received()
    desk.sent.clear()
    assert await digest.send_digest_if_due() == 1
    (mail,) = desk.sent
    assert mail["to"] == ["owner@example.test"] and "1 new question" in mail["subject"]
    assert "list-one@example.test" in mail["html"] and "How often has the crowd been right?" in mail["html"]
    assert "unsure: kind" in mail["html"] and "a short answer would do" in mail["html"]

    await questions.receive("list-two@example.test", "A question that arrives later the same day?", "en")
    assert await digest.send_digest_if_due() == 0, "one list a day"
    async with session() as db:                                # the next day
        (await db.get(Request, first.id)).digested_at = utcnow() - timedelta(days=1)
    assert await digest.send_digest_if_due() == 1
    assert "list-two@example.test" in desk.sent[-1]["html"] and "list-one@example.test" not in desk.sent[-1]["html"]
    assert await digest.send_digest_if_due(force=True) == 0, "nothing new, even when forced"
    await _close_all()


async def test_closing_and_unsubscribing(desk):
    request = await questions.receive("leaver@example.test", "A question from someone who then leaves?", "en", weekly_opt_in=True)
    async with session() as db:
        token = (await db.get(Subscriber, request.subscriber_id)).unsub_token
    assert not await questions.unsubscribe("no-such-token-anywhere")
    assert await questions.unsubscribe(token)
    async with session() as db:
        assert (await db.get(Request, request.id)).status == "closed" and not (await db.get(Subscriber, request.subscriber_id)).weekly_opt_in
    again = await questions.receive("leaver@example.test", "They may ask again later, may they not?", "en")
    assert (await questions.close(again.id)).status == "closed"
    with pytest.raises(QueueRuleError):
        await questions.close(again.id)


async def test_the_form_endpoint(desk, monkeypatch):
    monkeypatch.setattr(settings, "kirke_api_key", "test-key")
    monkeypatch.setattr(settings, "intake_open", True)
    api = httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://kirke-api", headers={"Authorization": "Bearer test-key"})
    body = {"question": "What did the whales do this week?", "email": "form@example.test", "lang": "en", "consent": True}
    answer = await api.post("/requests", json=body)
    assert answer.status_code == 201 and answer.json() == {"status": "received"}
    async with session() as db:
        asker = await db.scalar(select(Subscriber).where(Subscriber.email == "form@example.test"))
        assert asker.weekly_opt_in is False, "the site's form does not send weekly_opt_in: nobody is signed up for the weekly"
    assert (await api.post("/requests", json=body)).json()["detail"] == "open_question"
    assert (await api.post("/requests", json={**body, "email": "other@example.test", "consent": False})).status_code == 422
    assert (await api.post("/requests", json={**body, "email": "nope"})).status_code == 422
    assert (await api.post("/unsubscribe", json={"token": "x" * 24})).status_code == 404
    assert not desk.sent, "the API sends no mail and calls no model"
    monkeypatch.setattr(settings, "intake_open", False)
    assert (await api.post("/requests", json={**body, "email": "late@example.test"})).json()["detail"] == "coming_soon"
    await _close_all()


@pytest.mark.paid
async def test_the_real_guard_reads_a_question():
    reading = await guard.read_question("BTC bir haftada %13 düştü. Kalabalık panikledi mi?")
    assert reading["ok"] and reading["in_scope"] == "yes" and reading["answer_size"] in ("short_mail", "full_report")
    assert 0 < reading["probability"]["in_scope"] <= 1
    assert (await guard.read_question("Ethereum için kalabalık ne diyor?"))["in_scope"] == "no"
