"""A long-time holder's three states: a slice into a rally in profit, hold under water, give up
a slice only after long under water on a sharp day."""
from __future__ import annotations

from datetime import date, timedelta

from app.finance.ledger import mark_to_market
from app.finance.models import OrderSide, WalletState
from app.finance.reflexes import evaluate_reflexes, standing_orders_block
from app.finance.rules import HolderCycle, Reflexes

HC = HolderCycle(rally_profit_pct=20, rally_rise_pct=15, rally_sell_pct=5, give_up_days=180,
                 give_up_loss_pct=25, give_up_drop_pct=8, give_up_sell_pct=10, cooldown_days=14)
R = Reflexes(holder_cycle=HC)
DAY = date(2026, 11, 27)


def _state(pnl: float, days_under: int = 0, sold: date | None = None) -> WalletState:
    return WalletState(cash_usd=1_000, units=10.0, avg_entry=100.0, unrealized_pnl_pct=pnl,
                       days_under_water=days_under, last_sale_date=sold)


def test_in_profit_a_rally_sells_a_slice() -> None:
    closes = [100.0] * 20 + [104.0] * 10            # 30-day low 100; today 125 = +25% off the low
    fill = evaluate_reflexes(R, _state(25), 125.0, DAY, recent_closes=closes)
    assert fill is not None and fill.name == "holder_rally"
    assert fill.decision.action == OrderSide.SELL and fill.decision.size_pct == 5


def test_in_profit_without_a_rally_or_inside_the_cooldown_nothing() -> None:
    flat = [120.0] * 30                             # no rise off the low
    assert evaluate_reflexes(R, _state(25), 125.0, DAY, recent_closes=flat) is None
    closes = [100.0] * 30
    assert evaluate_reflexes(R, _state(25, sold=DAY - timedelta(days=5)), 125.0, DAY, recent_closes=closes) is None


def test_under_water_mid_fall_holds_even_on_a_sharp_day() -> None:
    closes = [80.0] * 29 + [75.0]                   # -9.3% on the day, 60 days under water
    assert evaluate_reflexes(R, _state(-31, days_under=60), 68.0, DAY, recent_closes=closes) is None


def test_long_under_water_deep_and_sharp_gives_up_a_slice() -> None:
    closes = [80.0] * 29 + [75.0]                   # today 68: -9.3% on the day
    fill = evaluate_reflexes(R, _state(-31, days_under=200), 68.0, DAY, recent_closes=closes)
    assert fill is not None and fill.name == "holder_give_up" and fill.decision.size_pct == 10
    # A quiet day the same long time under water: nothing.
    assert evaluate_reflexes(R, _state(-31, days_under=200), 74.0, DAY, recent_closes=closes) is None


def test_days_under_water_count_and_reset() -> None:
    s = WalletState(cash_usd=0, units=1.0, avg_entry=100.0, unrealized_pnl_pct=-5, days_in_position=40,
                    equity_usd=95.0, peak_equity_usd=100.0)
    first = mark_to_market(s, 90.0, DAY)            # an old state: starts from the days in position
    assert first.days_under_water == 41
    second = mark_to_market(first, 92.0, DAY + timedelta(days=1))
    assert second.days_under_water == 42
    back = mark_to_market(second, 101.0, DAY + timedelta(days=2))
    assert back.days_under_water == 0


def test_the_person_is_told_their_cycle() -> None:
    block = standing_orders_block(R)
    assert block["holder_cycle"]["in_profit_rally"]["sells_pct_of_holdings"] == 5
    assert block["holder_cycle"]["giving_up"]["after_days_under_water"] == 180
    assert block["holder_cycle"]["under_water_otherwise"] == "hold"
