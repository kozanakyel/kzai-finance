"""The night mail, on a real KZAI day: the summary is computed in code from the API's JSON (an old
day with the fields KZAI has since removed composes exactly like the same day without them), a
missing day gives the "no result" mail, and the worker sends each mail once at its hour. The
mailer is stood in for here, so no mail leaves; the runs rows go to the test database."""
from __future__ import annotations

import copy
from datetime import date, datetime, timezone

import pytest
import pytest_asyncio
from sqlalchemy import select

from app.config.settings import settings
from app.documents.daily_mail import compose_daily_mail
from app.infra.db.models import Run
from app.infra.db.session import session
from app.kzai.client import kzai_get
from app.kzai.days import load_days, sync_days
from app.kzai.temperaments import has_persona_code
from app.workflows.deterministic.daily_mail import flow as daily

DAY = date(2026, 11, 22)            # the first day of the forward-looking people: they carry tomorrow's outlook
BEFORE = date(2026, 11, 21)         # a day before them: the outlook key is there, empty


def _old_shape(raw: dict) -> dict:
    """The day as KZAI's API sent it before the release, whatever it sends today: with the analyst
    note, the payoff matrix, the trap side and the forced flows (a code in the note, to show it never leaks)."""
    old = copy.deepcopy(raw)
    old.setdefault("narrative", {"crowd_read": "FOMO-03 led the FOMO traders in.", "watch_tomorrow": ["a close under 60,000"]})
    old.setdefault("has_note", True)
    old.setdefault("payoff_matrix", [{"shock_pct": -5.0, "forced_sell_usd": 216000.0, "n_forced_sellers": 18,
                                      "forced_buy_usd": 0.0, "n_forced_buyers": 0}])
    old["run"]["trap_side"] = old["run"].get("trap_side") or "long_trap"
    old["run"]["forced_flows"] = old["run"].get("forced_flows") or old["payoff_matrix"]
    old["run"]["payload"].setdefault("narrative", old["narrative"])
    old["run"]["payload"].setdefault("society_memory", {"talk_of_the_town": ["WHALE-02 sold the top"]})
    return old


def _new_shape(raw: dict) -> dict:
    """The same day as KZAI's API sends it after the release: no analyst note, no payoff matrix,
    no trap side or forced flows, no society memory."""
    new = copy.deepcopy(raw)
    for key in ("narrative", "has_note", "payoff_matrix"):
        new.pop(key, None)
    new["run"]["trap_side"] = new["run"]["forced_flows"] = None
    for key in ("narrative", "society_memory"):
        new["run"]["payload"].pop(key, None)
    return new


@pytest_asyncio.fixture(scope="module")
async def days():
    await sync_days()
    stored = await load_days()
    _, raw = await kzai_get("day", DAY)
    _, before = await kzai_get("day", BEFORE)
    return {"old": _old_shape(raw), "before": before, "history": stored}


async def test_an_old_and_a_new_day_compose_alike(days):
    old = days["old"]
    mail = compose_daily_mail(DAY, old, days["history"], symbol="BTCUSDT")
    again = compose_daily_mail(DAY, _new_shape(old), days["history"], symbol="BTCUSDT")
    assert mail == again, "nothing the release removes is read"
    assert mail["kind"] == "summary" and mail["subject"] == "KZAI BTCUSDT 2026-11-22 · NEUTRAL"
    text, html = mail["text"], mail["html"]
    for line in ("Verdict: NEUTRAL · net flow +0.79% of crowd equity · inside the ±1% margin",
                 "Heads: buy 5 · sell 1 · hold 32 (3 of them asleep)",
                 "  FOMO traders          9   bought 5 · sold 0 · held 4 (1 asleep)",
                 "Orders: own decision 5 ($76,753) · rule 1 ($8,424) · schedule 0",
                 "Messages: 39 (13 posts · 21 in groups · 5 direct)",
                 "Tomorrow's outlook: up 1 · down 12 · flat 1 · unsure 20",
                 f"Belief: {old['belief_line']}", f"Rule check: {old['rule_check']['summary']}", "https://kzai.org"):
        assert line in text.splitlines(), line
    strip = next(line for line in text.splitlines() if line.startswith("The last 14 closes"))
    assert strip.endswith("21 ^  22 -")
    assert html.count("border-radius:7px") == 38, "one dot per person"
    assert "neutral ±1%" in html and 'href="https://kzai.org"' in html and "FOMO traders" in html
    for word in ("trap", "analyst", "payoff", "market maker"):
        assert word not in text.lower() and word not in html.lower(), word
    assert not has_persona_code(text) and not has_persona_code(html)
    print(text.encode("ascii", "replace").decode())


async def test_a_day_before_the_outlook_leaves_that_line_out(days):
    mail = compose_daily_mail(BEFORE, days["before"], days["history"], symbol="BTCUSDT")
    lines = mail["text"].splitlines()
    assert mail["subject"] == "KZAI BTCUSDT 2026-11-21 · BULLISH"
    assert "Verdict: BULLISH · net buyer +1.72% of crowd equity · 1.7× the ±1% margin" in lines
    assert "Orders: own decision 7 ($111,743) · rule 1 ($54,775) · schedule 0" in lines, "a whale's dip buy is a rule"
    assert not any(line.startswith("Tomorrow's outlook") for line in lines)
    assert next(line for line in lines if line.startswith("The last 14 closes")).endswith("21 ^"), "no later day in the strip"


async def test_a_missing_day_composes_the_no_result_mail():
    mail = compose_daily_mail(date(2026, 11, 23), None, symbol="BTCUSDT", reason="KZAI's API has no run stored for this day (HTTP 404).")
    assert mail["kind"] == "missing"
    assert mail["subject"] == "KZAI BTCUSDT 2026-11-23 · no result: it could not be produced"
    assert "No result for 2026-11-23; it could not be produced." in mail["text"].splitlines()
    assert "HTTP 404" in mail["text"] and "No result for 2026-11-23; it could not be produced." in mail["html"]
    raw, why = await daily.fetch_day(date(2020, 1, 1))
    assert raw is None and "HTTP 404" in why, "a day KZAI never ran is absent, not an error"


class Outbox:
    sent: list[dict] = []
    refuse = False

    @classmethod
    async def mail_owner(cls, mail: dict, tag: str) -> str | None:
        if cls.refuse:
            return None
        cls.sent.append({**mail, "tag": tag})
        return f"test-{len(cls.sent)}"


async def test_the_night_mail_goes_out_once_at_its_hour(days, monkeypatch):
    Outbox.sent, Outbox.refuse = [], False
    there: dict[date, dict] = {}
    looked: list[date] = []

    async def fetch(day: date):
        looked.append(day)
        return (there[day], None) if day in there else (None, "KZAI's API has no run stored for this day (HTTP 404).")

    async def stored() -> list[dict]:
        return days["history"]

    monkeypatch.setattr(daily, "fetch_day", fetch)
    monkeypatch.setattr(daily, "history", stored)
    monkeypatch.setattr(daily, "mail_owner", Outbox.mail_owner)
    monkeypatch.setattr(settings, "daily_mail_auto", True)
    monkeypatch.setattr(settings, "daily_mail_from_utc", "00:30")
    monkeypatch.setattr(settings, "daily_mail_missing_utc", "02:30")

    def at(day: int, hhmm: str) -> datetime:
        return datetime(2031, 1, day, int(hhmm[:2]), int(hhmm[3:]), tzinfo=timezone.utc)

    first = date(2031, 1, 1)
    assert await daily.run_if_due(at(2, "00:20")) is None and not looked, "nothing before 00:30"
    assert await daily.run_if_due(at(2, "00:35")) is None and looked == [first], "absent before 02:30: wait"
    missing = await daily.run_if_due(at(2, "02:30"))
    assert missing["status"] == "missing" and len(Outbox.sent) == 1
    assert Outbox.sent[0]["subject"] == "KZAI BTCUSDT 2031-01-01 · no result: it could not be produced"
    assert "Kirke looked at 02:30 UTC" in Outbox.sent[0]["text"] and Outbox.sent[0]["tag"] == "daily-missing"
    assert await daily.run_if_due(at(2, "02:35")) is None and len(Outbox.sent) == 1, "the no-result mail goes once"

    there[first] = days["old"]
    sent = await daily.run_if_due(at(2, "03:10"))
    assert sent["status"] == "sent" and Outbox.sent[-1]["subject"] == "KZAI BTCUSDT 2031-01-01 · NEUTRAL"
    n_looked = len(looked)
    assert await daily.run_if_due(at(2, "03:15")) is None and len(looked) == n_looked, "once sent, the API is not asked again"
    async with session() as db:
        rows = (await db.execute(select(Run).where(Run.kind == "daily", Run.window_end == first).order_by(Run.id))).scalars().all()
    assert [(r.status, r.window_start, r.title) for r in rows] == [
        ("missing", first, "KZAI BTCUSDT 2031-01-01 · no result: it could not be produced"),
        ("sent", first, "KZAI BTCUSDT 2031-01-01 · NEUTRAL")]

    second = date(2031, 1, 3)                     # there on the first look: the summary at once, and never twice
    there[second] = _new_shape(days["old"])
    assert (await daily.run_if_due(at(4, "00:31")))["status"] == "sent"
    assert await daily.run_if_due(at(4, "00:36")) is None and await daily.run_if_due(at(4, "05:00")) is None
    assert len(Outbox.sent) == 3

    third = date(2031, 1, 5)                      # a refused send is not recorded: the next round tries again
    there[third] = days["old"]
    Outbox.refuse = True
    assert (await daily.run_if_due(at(6, "00:30")))["status"] == "not sent"
    Outbox.refuse = False
    assert (await daily.run_if_due(at(6, "00:35")))["status"] == "sent" and len(Outbox.sent) == 4

    monkeypatch.setattr(settings, "daily_mail_auto", False)
    there[date(2031, 1, 7)] = days["old"]
    assert await daily.run_if_due(at(8, "01:00")) is None, "off means off"
