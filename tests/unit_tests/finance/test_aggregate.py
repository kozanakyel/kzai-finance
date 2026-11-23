"""Crowd aggregation and the market-maker book — free tier."""
from __future__ import annotations

import pytest

from app.finance.flows import aggregate_flows, crowd_implied_move_pct, verdict_from_flow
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


