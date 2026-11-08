"""The memory window the owner chose: 14 days of raw journal, the last 8 weeks, every month — free tier."""
from __future__ import annotations

import uuid
from datetime import date, timedelta

import pytest

from app.finance.models import Order, OrderSide, WalletState
from app.people.memory import memory_layers, recent_journal, week_memory
from app.people.models import PersonaDayRecord, PersonaDecision, PersonMemory
from app.people.stack import assemble_system_prompt

pytestmark = pytest.mark.free
TODAY = date(2026, 11, 8)


def _day(n: int, journal: str) -> PersonaDayRecord:
    s = WalletState(cash_usd=1.0, units=0.0, equity_usd=1.0)
    return PersonaDayRecord(run_id=uuid.uuid4(), population_id="p", persona_code="X", symbol="BTCUSDT",
                            simulation_date=TODAY - timedelta(days=n), archetype="a", model="m", state_before=s,
                            decision=PersonaDecision(trigger="t", action=OrderSide.HOLD, size_pct=0, journal=journal),
                            order=Order(side=OrderSide.HOLD, price=1.0), state_after=s)


def test_the_raw_journal_is_the_last_fourteen_days_dated_oldest_first():
    days = [_day(n, f"line {n}") for n in (20, 15, 14, 3, 1, 0)] + [_day(2, "")]
    assert recent_journal(days, TODAY) == [f"{(TODAY - timedelta(days=n)).isoformat()}: line {n}" for n in (14, 3, 1)]


def test_the_last_eight_weeks_and_every_month_enter_the_prompt():
    weeks = [PersonMemory(persona_code="X", kind="week", period_start=TODAY - timedelta(days=7 * i + 6),
                          period_end=TODAY - timedelta(days=7 * i), text=f"week {i}") for i in range(12)]
    months = [PersonMemory(persona_code="X", kind="month", period_start=date(2026, m, 1), period_end=date(2026, m, 28),
                           text=f"month {m}") for m in (8, 9, 10)]
    w, m = memory_layers(weeks + months)
    assert len(w) == 8 and w[-1].endswith("week 0") and w[0].endswith("week 7")
    assert [x.split(": ")[1] for x in m] == ["month 8", "month 9", "month 10"] and m[0].startswith("August 2026")
    prompt = assemble_system_prompt("common", "", "", "", ["old sunday"], "voice", "task", life="life", weeks=w, months=m)
    assert prompt.index("# My months") < prompt.index("# My last weeks") < prompt.index("# My voice")
    assert "old sunday" not in prompt, "the last Sunday is inside the weeks, not shown twice"


def test_a_sunday_becomes_that_weeks_memory():
    sunday = date(2026, 11, 1)
    m = week_memory("FOMO-08", sunday, ["The stop fired and I was glad.", " "], "A long week.")
    assert (m.kind, m.period_start, m.period_end) == ("week", date(2026, 10, 26), sunday)
    assert m.text == "The stop fired and I was glad.\nA long week."
    assert week_memory("FOMO-08", sunday, [], None) is None
