"""Ledger arithmetic — free tier, no I/O.

The property everything rests on: money is conserved. cash + btc*price before an
order equals cash + btc*price after it plus the fee, for every path.
"""
from __future__ import annotations

from datetime import date, timedelta

import pytest

from app.crowd.wallets import initial_state
from app.finance.ledger import apply_order, mark_to_market, personal_limits
from app.finance.models import OrderSide, TradingLimits
from app.people.models import Persona, PersonaDecision

SPEC = TradingLimits(archetype="fomo_trader", max_buy_pct_cash=90, max_sell_pct_holdings=100)
D0 = date(2026, 9, 1)


def _persona(cash: float = 10_000.0, frac: float = 0.0) -> Persona:
    return Persona(
        population_id="t", persona_code="FOMO-01", symbol="BTCUSDT", archetype="fomo_trader",
        model_provider="openai", model="gpt-5-nano", initial_cash_usd=cash, initial_asset_fraction=frac,
    )


def _equity(state, price):
    return state.cash_usd + state.units * price


def test_initial_state_starts_flat_on_pnl() -> None:
    s = initial_state(_persona(10_000, 0.4), 50_000)
    assert s.cash_usd == pytest.approx(6_000)
    assert s.units == pytest.approx(0.08)
    assert s.avg_entry == 50_000
    assert s.unrealized_pnl_pct == 0.0
    assert s.equity_usd == pytest.approx(10_000)


def test_initial_state_all_cash_has_null_entry() -> None:
    s = initial_state(_persona(1_000, 0.0), 50_000)
    assert s.units == 0
    assert s.avg_entry is None
    assert s.unrealized_pnl_pct is None


def test_buy_conserves_money_and_sets_entry() -> None:
    s0 = initial_state(_persona(10_000), 50_000)
    d = PersonaDecision(trigger="momentum_chase", action=OrderSide.BUY, size_pct=50, confidence=0.8, journal="in")
    s1, order = apply_order(s0, d, 50_000, SPEC, D0)
    assert order.side == OrderSide.BUY
    assert order.usd == pytest.approx(5_000)
    assert s1.cash_usd == pytest.approx(5_000)
    assert _equity(s1, 50_000) + order.fee_usd == pytest.approx(_equity(s0, 50_000), abs=0.01)
    assert s1.avg_entry == pytest.approx(50_000)
    assert s1.last_actions == ["BUY"]
    assert s1.journal == ["in"]


def test_buy_is_capped_by_spec() -> None:
    spec = TradingLimits(archetype="cautious_investor", max_buy_pct_cash=10, max_sell_pct_holdings=25)
    s0 = initial_state(_persona(10_000), 50_000)
    d = PersonaDecision(action=OrderSide.BUY, size_pct=80, journal="x")
    s1, order = apply_order(s0, d, 50_000, spec, D0)
    assert order.capped is True
    assert order.executed_pct == 10
    assert s1.cash_usd == pytest.approx(9_000)


def test_sell_realizes_pnl_against_average_entry() -> None:
    s0 = initial_state(_persona(10_000, 1.0), 50_000)       # 0.2 BTC at 50k
    s_marked = mark_to_market(s0, 60_000, D0 + timedelta(days=1))
    assert s_marked.unrealized_pnl_pct == pytest.approx(20.0)
    d = PersonaDecision(action=OrderSide.SELL, size_pct=50, journal="trim")
    s1, order = apply_order(s_marked, d, 60_000, SPEC, D0 + timedelta(days=1))
    assert order.side == OrderSide.SELL
    assert order.units == pytest.approx(-0.1)
    assert s1.realized_pnl_usd == pytest.approx(1_000)      # 0.1 * (60k - 50k)
    assert s1.units == pytest.approx(0.1)
    assert s1.last_sale_price == 60_000
    assert _equity(s1, 60_000) + order.fee_usd == pytest.approx(_equity(s_marked, 60_000), abs=0.01)


def test_full_sell_clears_entry_and_position_counters() -> None:
    s0 = initial_state(_persona(10_000, 0.5), 50_000)
    d = PersonaDecision(action=OrderSide.SELL, size_pct=100, journal="out")
    s1, _ = apply_order(s0, d, 50_000, SPEC, D0)
    assert s1.units == 0.0
    assert s1.avg_entry is None
    assert s1.unrealized_pnl_pct is None
    assert s1.days_in_position == 0


def test_hold_and_tiny_orders_do_nothing_but_journal() -> None:
    s0 = initial_state(_persona(10.0), 50_000)              # $10 cash, below MIN_ORDER
    d = PersonaDecision(action=OrderSide.BUY, size_pct=10, journal="tiny")
    s1, order = apply_order(s0, d, 50_000, SPEC, D0)
    assert order.side == OrderSide.HOLD
    assert s1.cash_usd == s0.cash_usd
    assert s1.journal == ["tiny"]


def test_sell_with_nothing_held_is_a_hold() -> None:
    s0 = initial_state(_persona(1_000, 0.0), 50_000)
    d = PersonaDecision(action=OrderSide.SELL, size_pct=100, journal="panic")
    _, order = apply_order(s0, d, 50_000, SPEC, D0)
    assert order.side == OrderSide.HOLD


def test_mark_to_market_tracks_streak_drawdown_and_mood() -> None:
    s = initial_state(_persona(10_000, 1.0), 50_000)
    s = mark_to_market(s, 48_000, D0 + timedelta(days=1))
    assert s.losing_streak == 1
    assert s.days_in_position == 1
    s = mark_to_market(s, 46_000, D0 + timedelta(days=2))
    assert s.losing_streak == 2
    assert s.drawdown_pct == pytest.approx(-8.0)
    assert s.unrealized_pnl_pct == pytest.approx(-8.0)
    assert s.mood == "anxious"
    s = mark_to_market(s, 47_000, D0 + timedelta(days=3))
    assert s.losing_streak == 0


def test_regret_flag_after_selling_before_a_rally() -> None:
    s = initial_state(_persona(10_000, 1.0), 50_000)
    s, _ = apply_order(s, PersonaDecision(action=OrderSide.SELL, size_pct=100, journal="out"), 50_000, SPEC, D0)
    s = mark_to_market(s, 52_000, D0 + timedelta(days=2))   # +4% within 5 days
    assert s.regret_flag is True
    assert s.mood == "regretful"
    s = mark_to_market(s, 52_000, D0 + timedelta(days=9))   # lookback expired
    assert s.regret_flag is False


def test_journal_and_actions_are_bounded() -> None:
    s = initial_state(_persona(100_000), 50_000)
    for i in range(8):
        s, _ = apply_order(s, PersonaDecision(action=OrderSide.HOLD, journal=f"day {i}"), 50_000, SPEC, D0)
    assert len(s.journal) == 5
    assert s.journal[-1] == "day 7"
    assert len(s.last_actions) == 3


def test_price_must_be_positive() -> None:
    with pytest.raises(ValueError):
        initial_state(_persona(), 0)


def test_personal_spec_only_tightens_the_buy_cap() -> None:
    spec = TradingLimits(archetype="fomo_trader", max_buy_pct_cash=90.0, max_sell_pct_holdings=100.0)
    assert personal_limits(spec, {}) is spec
    assert personal_limits(spec, {"max_buy_pct": 95.0}).max_buy_pct_cash == 90.0
    tight = personal_limits(spec, {"max_buy_pct": 55.0})
    assert tight.max_buy_pct_cash == 55.0 and tight.max_sell_pct_holdings == 100.0

    state = initial_state(_persona(cash=10_000.0), 80_000.0)
    decision = PersonaDecision(trigger="momentum_chase", action=OrderSide.BUY, size_pct=85.0, confidence=0.8)
    _, order = apply_order(state, decision, 80_000.0, tight, date(2026, 9, 30))
    assert order.executed_pct == 55.0 and order.capped
    assert order.usd == pytest.approx(5_500.0)


def test_order_capacity_says_who_can_place_an_order_at_all() -> None:
    """Eight FOMO traders held under $6 on 2026-09-30 and could
    decide BUY every day without being able to buy."""
    from app.finance.ledger import order_capacity

    broke = initial_state(_persona(5.0, 0.0), 50_000)
    assert order_capacity(broke, SPEC, 50_000) == (False, False)
    all_in = initial_state(_persona(10_000, 1.0), 50_000)
    assert order_capacity(all_in, SPEC, 50_000) == (False, True)
    mixed = initial_state(_persona(10_000, 0.5), 50_000)
    assert order_capacity(mixed, SPEC, 50_000) == (True, True)
    # The person's own cap counts: 90% of $6 clears $5, 40% does not.
    six = initial_state(_persona(6.0, 0.0), 50_000)
    assert order_capacity(six, SPEC, 50_000) == (True, False)
    assert order_capacity(six, personal_limits(SPEC, {"max_buy_pct": 40}), 50_000) == (False, False)
    with pytest.raises(ValueError):
        order_capacity(mixed, SPEC, 0)


def test_a_sale_that_would_leave_dust_sells_everything() -> None:
    """METH-07 sold a light tenth of a tenth for weeks; a remainder under 2% of equity is closed."""
    from app.finance.ledger import DUST_SHARE

    spec = TradingLimits(archetype="methodical_investor", max_buy_pct_cash=15, max_sell_pct_holdings=40)
    s = initial_state(_persona(500_000, 0.021), 50_000)            # $10,500 in coins, 2.1% of equity
    assert s.units * 0.9 * 50_000 < DUST_SHARE * s.equity_usd
    after, order = apply_order(s, PersonaDecision(action=OrderSide.SELL, size_pct=10, journal="a tenth"), 50_000, spec, D0)
    assert order.executed_pct == 100.0 and after.units == 0.0, "1.9% left would be dust"
    assert order.usd == -10_500
    kept = initial_state(_persona(500_000, 0.03), 50_000)          # 2.7% would be left: still a position
    _, order = apply_order(kept, PersonaDecision(action=OrderSide.SELL, size_pct=10, journal="a tenth"), 50_000, spec, D0)
    assert order.executed_pct == 10.0
    big = initial_state(_persona(500_000, 0.5), 50_000)
    after, order = apply_order(big, PersonaDecision(action=OrderSide.SELL, size_pct=10, journal="a tenth"), 50_000, spec, D0)
    assert order.executed_pct == 10.0 and after.units > 0, "a real position keeps its size"
