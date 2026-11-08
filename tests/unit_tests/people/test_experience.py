"""Experience facts from a known ledger and the belief filter — free tier, pure."""
from __future__ import annotations

from datetime import date, timedelta
from uuid import uuid4

import pytest

from app.finance.models import Order, OrderSide, WalletState
from app.people.experience import experience_facts
from app.people.memory import beliefs_grounded
from app.people.models import PersonaDayRecord, PersonaDecision

pytestmark = pytest.mark.free
TODAY = date(2026, 10, 11)


def _day(offset: int, side: OrderSide, price: float, *, source="decision", trigger="judgement", asleep=False,
         realized=0.0, drawdown=0.0, deposits=0.0) -> PersonaDayRecord:
    state = WalletState(cash_usd=100.0, units=1.0, equity_usd=100.0 + price, realized_pnl_usd=realized,
                         drawdown_pct=drawdown, deposits_total_usd=deposits)
    return PersonaDayRecord(
        run_id=uuid4(), population_id="crowd-v2", persona_code="FOMO-03", symbol="BTCUSDT",
        simulation_date=TODAY - timedelta(days=offset), archetype="fomo_trader", model="m", state_before=state,
        decision=PersonaDecision(trigger=trigger, action=side, order_source=source, asleep=asleep),
        order=Order(side=side, usd=100.0 if side == OrderSide.BUY else -100.0 if side == OrderSide.SELL else 0.0, price=price),
        state_after=state,
    )


def test_facts_count_trades_outcomes_a_week_later_and_what_fired() -> None:
    days = [
        _day(20, OrderSide.BUY, 100.0),                # a week later: 110 -> above entry
        _day(13, OrderSide.HOLD, 110.0),
        _day(12, OrderSide.SELL, 112.0, source="reflex", trigger="take_profit"),   # a week later: 105 -> below sale
        _day(9, OrderSide.BUY, 108.0),                 # a week later: 101 -> below entry
        _day(5, OrderSide.HOLD, 105.0, asleep=True, source="asleep", trigger="none"),
        _day(2, OrderSide.HOLD, 101.0, drawdown=-6.3, realized=12.0, deposits=50.0),
        _day(1, OrderSide.BUY, 103.0, source="schedule", trigger="dca", realized=12.0, drawdown=-4.0, deposits=50.0),
        _day(45, OrderSide.SELL, 90.0),                # older than a month: still part of my history
    ]
    facts = experience_facts(days, TODAY)
    assert facts == [
        "In my 8 days here I traded 5 times (3 buys, 2 sells) and sat still 3 days.",
        "1 of my 2 buys were above my entry 7 days later.",
        "1 of my 2 sells were below my sale price 7 days later.",
        "My realized P&L is 12 USD; my deepest drawdown so far was -6.3%.",
        "50 USD of my equity arrived as deposits, not as gains.",
        "My standing orders fired 2 times (dca, take_profit) without asking me.",
        "I did not look at the market on 1 of those days.",
    ]
    assert experience_facts([], TODAY) == [] and experience_facts([_day(0, OrderSide.BUY, 1.0)], TODAY) == [], "today is not history"
    assert experience_facts([_day(45, OrderSide.SELL, 90.0)], TODAY), "the whole history counts, nothing is cut"
    assert experience_facts([_day(45, OrderSide.SELL, 90.0)], TODAY, window_days=30) == [], "a window only when asked"


def test_a_belief_needs_a_fact_behind_it() -> None:
    facts = ["1 of my 2 buys were above my entry 7 days later.", "My realized P&L is 12 USD; my deepest drawdown in the window was -6.3%."]
    kept = beliefs_grounded(
        [
            ("Half my buys worked; I will size smaller.", "1 of my 2 buys were above my entry 7 days later."),
            ("The Fed will cut.", "everyone says so"),
            ("Drawdowns hurt.", "my deepest drawdown in the window was -6.3%"),        # a fact quoted in part
            ("", facts[0]),
            ("No fact.", ""),
        ],
        facts,
    )
    assert kept == [
        ("Half my buys worked; I will size smaller.", "1 of my 2 buys were above my entry 7 days later."),
        ("Drawdowns hurt.", "my deepest drawdown in the window was -6.3%"),
    ]
    assert beliefs_grounded([("x", "short")], ["a short fact about something"]) == [], "a fragment under 12 characters is not a citation"
