"""Crowd aggregation, market-maker book and payoff matrix — free tier."""
from __future__ import annotations

import pytest

from app.crowd.wallets import forced_flows
from app.finance.flows import aggregate_flows, crowd_implied_move_pct, verdict_from_flow
from app.finance.market_maker import update_market_maker
from app.finance.models import (
    MarketMakerBook,
    Order,
    OrderSide,
    TradingLimits,
    WalletState,
)
from app.finance.payoff import trap_side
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


def test_forced_flows_use_real_positions_and_traits() -> None:
    specs = {
        "fomo_trader": TradingLimits(archetype="fomo_trader", max_buy_pct_cash=90, max_sell_pct_holdings=100, forced_sell_pct=80, chase_pct=40),
        "methodical_investor": TradingLimits(archetype="methodical_investor", max_buy_pct_cash=15, max_sell_pct_holdings=40),
    }
    personas = [_persona("FOMO-01", "fomo_trader", tol=4.0), _persona("METH-01", "methodical_investor", tol=20.0)]
    states = [_state(1_000, 0.1, entry=51_000), _state(50_000, 1.0, entry=40_000)]
    flows = forced_flows(personas, states, specs, price=50_000, shocks_pct=(-3.0, 3.0))
    down = next(f for f in flows if f.shock_pct == -3.0)
    up = next(f for f in flows if f.shock_pct == 3.0)
    # FOMO at 51k entry is -4.9% at 48.5k -> beyond 4% tolerance -> forced sale of 80%.
    assert down.n_forced_sellers == 1
    assert down.forced_sell_usd == pytest.approx(0.1 * 48_500 * 0.8)
    # Methodical has no forced rule; only FOMO chases on the way up.
    assert up.n_forced_buyers == 1
    assert up.forced_buy_usd == pytest.approx(400)
    assert trap_side(flows, 100_000) == "longs_exposed"


def test_trap_side_none_without_exposure() -> None:
    assert trap_side([], 1.0) == "none"


def test_a_side_is_named_only_past_one_percent_of_crowd_equity() -> None:
    from app.finance.models import ForcedFlow

    def matrix(sell3: float, buy3: float) -> list[ForcedFlow]:
        return [ForcedFlow(shock_pct=-3.0, forced_sell_usd=sell3), ForcedFlow(shock_pct=3.0, forced_buy_usd=buy3)]

    equity = 8_583_128.0                                   # the crowd on 21 Nov 2026
    assert trap_side(matrix(7_295.0, 0.0), equity) == "none", "a $7,295 stop (0.08%) exposes nobody"
    assert trap_side(matrix(85_000.0, 0.0), equity) == "none", "just under the 1% line"
    assert trap_side(matrix(85_832.0, 0.0), equity) == "longs_exposed"
    assert trap_side(matrix(0.0, 90_000.0), equity) == "shorts_exposed"
    assert trap_side(matrix(90_000.0, 88_000.0), equity) == "balanced"
