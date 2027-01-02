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
from app.infra.storage.base import new_secret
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
    raw, why = await daily.fetch_day(date(2020, 1, 1), "BTCUSDT")
    assert raw is None and "HTTP 404" in why, "a day KZAI never ran is absent, not an error"


ALT_DAY = date(2026, 12, 19)        # the first day of the altcoin crowds


async def test_an_altcoin_day_composes_its_own_mail():
    for symbol, coin in (("ETHUSDT", "Ethereum"), ("STRKUSDT", "Starknet")):
        raw, why = await daily.fetch_day(ALT_DAY, symbol)
        assert raw is not None, why
        assert raw["run"]["symbol"] == symbol
        history = await daily.history(symbol, ALT_DAY)
        assert all(d["run"]["symbol"] == symbol for d in history), "the strip is the coin's own days"
        mail = compose_daily_mail(ALT_DAY, raw, history, symbol=symbol)
        verdict = raw["run"]["verdict"].upper()
        assert mail["kind"] == "summary" and mail["subject"] == f"KZAI {symbol} 2026-12-19 · {verdict}", coin
        assert f"KZAI · {symbol} · 2026-12-19 (live) · 38 people" in mail["text"].splitlines()
        assert mail["html"].count("border-radius:7px") == 38, "one dot per person"
    raw, why = await daily.fetch_day(date(2026, 12, 1), "ETHUSDT")
    assert raw is None and "HTTP 404" in why, "before its first day an altcoin is absent, not an error"


class Outbox:
    sent: list[dict] = []
    refuse = False

    @classmethod
    async def mail_owner(cls, mail: dict, tag: str) -> str | None:
        if cls.refuse:
            return None
        cls.sent.append({**mail, "tag": tag})
        return f"test-{len(cls.sent)}"


@pytest.mark.parametrize("case", ["complete", "partial", "empty", "legacy", "wrong", "retry", "concurrent"])
async def test_combined_letter(case, days, monkeypatch):
    import asyncio

    calls = []

    async def fake_request(key, instructions, payload):
        calls.append(key)
        return '{"title":"BTC at the close","note":"BTC had {BTC.buyers} buyers at the close. The count includes completed orders and measures what the simulated crowd did today, separately from its views on tomorrow."}'

    monkeypatch.setattr(daily.editor.night_note, "routes", lambda: ["primary"])
    monkeypatch.setattr(daily.editor.night_note, "request", fake_request)
    coins = ["BTCUSDT", "ETHUSDT", "STRKUSDT", "SOLUSDT"]
    day = date(2031, 1, 1 + ["complete", "partial", "empty", "legacy", "wrong", "retry", "concurrent"].index(case))
    now = datetime(2031, 1, day.day + 1, 2, 30, tzinfo=timezone.utc)
    late = set(coins if case == "empty" else coins[-1:] if case == "partial" else [])
    looked = []

    async def fetch(d, symbol):
        looked.append(symbol)
        if symbol in late:
            return None, "HTTP 404"
        raw = copy.deepcopy(days["old"])
        raw["run"].update(symbol=symbol, simulation_date=str(d), mode="live")
        if symbol == "SOLUSDT" and case == "wrong":
            raw["run"]["symbol"] = "ETHUSDT"
        return raw, None

    async def history(symbol, d):
        return []

    monkeypatch.setattr(daily, "symbols", lambda: coins)
    monkeypatch.setattr(daily, "fetch_day", fetch)
    monkeypatch.setattr(daily, "history", history)
    monkeypatch.setattr(daily, "mail_owner", Outbox.mail_owner)
    monkeypatch.setattr(settings, "daily_mail_auto", True)
    monkeypatch.setattr(settings, "daily_mail_from_utc", "01:17")
    monkeypatch.setattr(settings, "daily_mail_missing_utc", "02:30")
    Outbox.sent, Outbox.refuse = [], case == "retry"
    assert await daily.run_if_due(now.replace(hour=0)) is None and not looked
    if case == "legacy":
        async with session() as db:
            db.add(Run(kind="daily", status="sent", window_start=day, window_end=day,
                       title=f"KZAI BTCUSDT {day}", secret=new_secret(), prompt_version="none"))
        assert await daily.run_if_due(now) is None and not looked
        return
    if late or case == "wrong":
        assert await daily.run_if_due(now.replace(minute=29)) is None and not Outbox.sent
    if case == "retry":
        assert (await daily.run_if_due(now))[0]["status"] == "pending"
        assert not Outbox.sent
        Outbox.refuse = False
        late.update(coins)
    if case == "concurrent":
        await asyncio.gather(daily.run_if_due(now), daily.run_if_due(now))
    else:
        await daily.run_if_due(now)
    late.clear()
    assert await daily.run_if_due(now) is None
    # The fake writes the letter but no coin page, so its one answer is sent back once.
    assert len(calls) == (0 if case == "empty" else 2)
    assert len(Outbox.sent) == 1
    mail = Outbox.sent[0]
    count = {"partial": 3, "empty": 0, "wrong": 3}.get(case, 4)
    assert f"{count}/4" in mail["subject"]
    assert mail["key"] == f"kirke-night-{day}"
    assert all(s in mail["text"] and s[:-4] in mail["html"] for s in coins)
    if count:
        for part in ("html", "text"):
            assert "BTC at the close" in mail[part] and "no model wrote" not in mail[part]
    assert "FOMO-03" not in mail["html"] + mail["text"]
    if count < 4:
        assert "MISSING" in mail["html"]
    async with session() as db:
        run = (await db.scalars(select(Run).where(Run.window_end == day, Run.kind == "daily"))).one()
        assert run.status == "sent" and "mail" not in run.output
        assert len(run.output["missing"]) == 4 - count


async def test_manual_preview(days, monkeypatch):
    async def fetch(d, symbol):
        return None, "HTTP 404"

    monkeypatch.setattr(daily, "fetch_day", fetch)
    monkeypatch.setattr(daily, "mail_owner", Outbox.mail_owner)
    Outbox.sent = []
    result = await daily.send_daily_mail(DAY, dry_run=True)
    assert not Outbox.sent and f"0/{len(daily.symbols())}" in result["subject"]
