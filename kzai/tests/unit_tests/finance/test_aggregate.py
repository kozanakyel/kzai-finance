"""Crowd aggregation and the market-maker book — free tier."""
from __future__ import annotations

import pytest

from app.finance.flows import aggregate_flows, crowd_implied_move_pct, split_flows, verdict_from_flow
from app.finance.market_maker import update_market_maker
from app.finance.models import (
    MarketMakerBook,
    Order,
    OrderSide,
    WalletState,
)
from app.people.models import Persona


def _state(cash, btc, entry=None):
    return WalletState(cash_usd=cash, units=btc, avg_entry=entry, equity_usd=cash + btc * 50_000)


def _persona(code, arch, tol=5.0):
    return Persona(
        population_id="t", persona_code=code, symbol="BTCUSDT", archetype=arch,
        model_provider="openai", model="gpt-5-nano", initial_cash_usd=1.0,
        traits={"loss_tolerance_pct": tol},
    )


def test_flows_and_herding_by_heads_and_capital() -> None:
    orders = [
        Order(side=OrderSide.BUY, usd=1_000, units=0.02, price=50_000),
        Order(side=OrderSide.BUY, usd=500, units=0.01, price=50_000),
        Order(side=OrderSide.SELL, usd=-3_000, units=-0.06, price=50_000),
        Order(side=OrderSide.HOLD, price=50_000),
    ]
    states = [_state(10_000, 0)] * 4
    f = aggregate_flows(orders, states)
    assert f["buy_usd"] == 1_500 and f["sell_usd"] == 3_000
    assert f["net_flow_usd"] == -1_500 and f["gross_flow_usd"] == 4_500
    assert f["heads_buy"] == 2 and f["heads_sell"] == 1 and f["heads_hold"] == 1
    # Two buyers, one seller by heads; but the seller moved twice the money.
    assert f["headcount_herding"] == pytest.approx(0.25)
    assert f["capital_herding"] == pytest.approx(-1_500 / 4_500, abs=1e-4)
    assert f["flow_ratio"] == pytest.approx(-1_500 / 40_000, abs=1e-6)


def test_capital_herding_is_null_when_nobody_trades() -> None:
    f = aggregate_flows([Order(side=OrderSide.HOLD, price=1)], [_state(1, 0)])
    assert f["capital_herding"] is None
    assert f["headcount_herding"] == 0.0


def test_verdict_is_neutral_inside_the_margin() -> None:
    assert verdict_from_flow(0.005) == "neutral"
    assert verdict_from_flow(0.02) == "bullish"
    assert verdict_from_flow(-0.02) == "bearish"
    assert verdict_from_flow(0.0) == "neutral"


def test_implied_move_is_linear_and_disclosed() -> None:
    assert crowd_implied_move_pct(0.02, coefficient=0.5) == pytest.approx(1.0)
    assert crowd_implied_move_pct(-0.01) == pytest.approx(-0.5)


def test_market_maker_takes_the_other_side_and_keeps_fees() -> None:
    book = MarketMakerBook()
    orders = [
        Order(side=OrderSide.BUY, usd=10_000, units=0.2, price=50_000, fee_usd=10),
        Order(side=OrderSide.SELL, usd=-2_500, units=-0.05, price=50_000, fee_usd=2.5),
    ]
    book = update_market_maker(book, orders, 50_000)
    assert book.inventory_units == pytest.approx(-0.15)      # crowd net bought 0.15
    assert book.cash_usd == pytest.approx(7_500 + 12.5)
    assert book.fee_income_usd == pytest.approx(12.5)
    assert book.equity_usd == pytest.approx(7_512.5 - 0.15 * 50_000)
    # If price then falls, the short inventory gains.
    later = update_market_maker(book, [], 40_000)
    assert later.equity_usd > book.equity_usd




def _sell(usd: float) -> Order:
    return Order(side=OrderSide.SELL, usd=-usd, units=-1, price=100)


def _buy(usd: float) -> Order:
    return Order(side=OrderSide.BUY, usd=usd, units=1, price=100)


def test_the_split_separates_what_people_decided_from_what_a_rule_sold() -> None:
    rows = [
        ("decision", "judgement", _buy(500)),
        ("decision", "judgement", _sell(200)),
        ("reflex", "stop_loss", _sell(4_000)),
        ("reflex", "stop_loss", _sell(1_000)),
        ("reflex", "take_profit", _sell(300)),
        ("schedule", "dca", _buy(100)),
        ("asleep", "asleep", Order(side=OrderSide.HOLD, price=100)),
    ]
    split = split_flows(rows, equity_usd=100_000, margin=0.01)
    assert (split.own.n_buys, split.own.n_sells, split.own.net_usd) == (1, 1, 300)
    assert (split.automatic.n_buys, split.automatic.n_sells, split.automatic.net_usd) == (1, 3, -5_200)
    assert [(r.rule, r.n_sells, r.net_usd) for r in split.rules] == [
        ("stop_loss", 2, -5_000), ("take_profit", 1, -300), ("dca", 0, 100)]
    # The two parts share one divisor, so they add up to the ratio the verdict was read from.
    whole = aggregate_flows([o for _, _, o in rows], [_state(100_000, 0)])
    assert split.own.flow_ratio + split.automatic.flow_ratio == pytest.approx(whole["flow_ratio"])
    assert split.verdict == verdict_from_flow(whole["flow_ratio"], 0.01) == "bearish"
    assert split.own_verdict == "neutral" and split.automatic_changed_verdict


def test_the_split_of_a_day_without_automatic_orders_reads_the_same() -> None:
    split = split_flows([("decision", "judgement", _buy(2_000))], equity_usd=100_000, margin=0.01)
    assert split.verdict == split.own_verdict == "bullish"
    assert not split.automatic_changed_verdict and split.rules == [] and split.automatic.flow_ratio == 0


def test_the_split_of_an_empty_crowd_is_neutral_and_never_divides_by_zero() -> None:
    split = split_flows([], equity_usd=0)
    assert split.verdict == split.own_verdict == "neutral"
