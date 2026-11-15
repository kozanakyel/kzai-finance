"""The queue's rules against the real Postgres: five a day, first come first served, one open
request per email, and the first reports waiting for approval."""
from __future__ import annotations

from datetime import timedelta

import pytest

from desk.config.settings import settings
from desk.infra.db.models import Report, Request, Subscriber
from desk.infra.db.session import session
from desk.intake import service as intake
from desk.shared.clock import today
from desk.shared.errors import QueueRuleError


async def test_five_a_day_then_the_next_day_and_fifo():
    requests = [await intake.ask(f"reader{i}@example.test", f"Question {i}?", "en") for i in range(7)]
    days = [r.scheduled_for for r in requests]
    first = days[0]
    assert days[:settings.reports_per_day] == [first] * settings.reports_per_day
    assert days[settings.reports_per_day:] == [first + timedelta(days=1)] * 2
    due = await intake.due_requests()
    ours = [r.id for r in requests if r.scheduled_for <= today()]
    assert [i for i in due if i in ours] == ours, "due requests come oldest first"

    async with session() as db:
        subscriber = await db.get(Subscriber, requests[0].subscriber_id)
        assert subscriber.role == "reader" and subscriber.confirmed_at and len(subscriber.code) == 8
        assert "@" not in subscriber.code and subscriber.unsub_token
        for request in requests:                    # leave the queue empty for the other tests
            (await db.get(Request, request.id)).status = "rejected"


async def test_one_open_request_per_email_until_the_report_is_sent():
    first = await intake.ask("once@example.test", "First question?", "tr")
    with pytest.raises(QueueRuleError):
        await intake.ask("once@example.test", "Second question?", "tr")

    async with session() as db:                      # the report is written but not yet sent: still open
        (await db.get(Request, first.id)).status = "done"
        report = Report(request_id=first.id, status="awaiting_approval", prompt_version="test")
        db.add(report)
        await db.flush()
        report_id = report.id
    with pytest.raises(QueueRuleError):
        await intake.ask("once@example.test", "Second question?", "tr")

    with pytest.raises(QueueRuleError):
        await intake.approve(10_000_000)
    assert (await intake.approve(report_id)).status == "approved"
    with pytest.raises(QueueRuleError):
        await intake.approve(report_id)              # already approved

    async with session() as db:
        (await db.get(Report, report_id)).status = "sent"
    second = await intake.ask("once@example.test", "Second question?", "tr")
    assert second.status == "queued"
    async with session() as db:
        (await db.get(Request, second.id)).status = "rejected"


async def test_owner_has_no_cap_and_bad_input_is_refused():
    asked = [await intake.ask("owner-queue@example.test", f"Owner question {i}?", "tr", owner=True) for i in range(7)]
    assert {r.scheduled_for for r in asked} == {today()}
    with pytest.raises(QueueRuleError):
        await intake.ask("x@example.test", "   ", "en")
    with pytest.raises(QueueRuleError):
        await intake.ask("x@example.test", "A question?", "de")
    async with session() as db:
        for request in asked:
            (await db.get(Request, request.id)).status = "rejected"


async def test_first_reports_need_manual_approval():
    request = await intake.ask("approval@example.test", "Does this wait?", "en", owner=True)
    async with session() as db:
        report = Report(request_id=request.id, status="writing", prompt_version="test")
        db.add(report)
        await db.flush()
        assert await intake.needs_manual_approval(db, report.id)
        (await db.get(Request, request.id)).status = "rejected"
        report.status = "rejected"
