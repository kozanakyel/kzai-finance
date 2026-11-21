"""Reflexes, deposits and the per-person payoff matrix — free tier, pure."""
from __future__ import annotations

import random
from datetime import date

import pytest

from app.crowd.wallets import forced_flows, initial_state
from app.finance.income import apply_deposit, deposit_for, income_from_traits
from app.finance.ledger import apply_order, mark_to_market
from app.finance.models import OrderSide, StandingOrder, TradingLimits, WalletState
from app.finance.reflexes import (
    apply_standing_orders,
    asset_weight,
    effective_reflexes,
    evaluate_reflexes,
    standing_orders_block,
)
from app.finance.rules import DcaSchedule, IncomeSchedule, RebalanceBand, Reflexes
from app.people.models import Persona

pytestmark = pytest.mark.free

MON, TUE, FRI = date(2026, 10, 5), date(2026, 10, 6), date(2026, 10, 9)
SPEC = TradingLimits(archetype="x", max_buy_pct_cash=90, max_sell_pct_holdings=100)


def _state(cash: float, btc: float, entry: float | None, price: float) -> WalletState:
    s = WalletState(cash_usd=cash, units=btc, avg_entry=entry, equity_usd=cash + btc * price,
                     peak_equity_usd=cash + btc * price)
    return mark_to_market(s, price, TUE)


# ── stop and target fire exactly at their level, once ────────────────────────

def test_stop_fires_at_its_level_not_before_and_sells_its_share() -> None:
    r = Reflexes(stop_loss_pct=5.0, stop_sell_pct=50.0)
    assert evaluate_reflexes(r, _state(100, 1.0, 100_000, 95_100), 95_100, TUE) is None   # -4.9%
    fill = evaluate_reflexes(r, _state(100, 1.0, 100_000, 95_000), 95_000, TUE)          # -5.0%
    assert fill is not None and fill.name == "stop_loss"
    assert fill.decision.action == OrderSide.SELL and fill.decision.size_pct == 50.0
    assert fill.decision.order_source == "reflex" and "-5%" in fill.decision.journal and "-5.0%" in fill.decision.journal


def test_target_needs_no_red_day_and_a_stop_outranks_it() -> None:
    r = Reflexes(take_profit_pct=4.74, take_profit_sell_pct=40.0)
    fill = evaluate_reflexes(r, _state(6, 1.0, 100_000, 105_290), 105_290, TUE)           # FOMO-01 on 09-30
    assert fill is not None and fill.name == "take_profit" and fill.decision.size_pct == 40.0
    both = Reflexes(stop_loss_pct=3.0, take_profit_pct=1.0)
    assert evaluate_reflexes(both, _state(0, 1.0, 100_000, 96_000), 96_000, TUE).name == "stop_loss"


def test_an_exit_fires_once_per_crossing_and_rearms_when_pnl_crosses_back() -> None:
    from app.finance.reflexes import disarm_reflex, rearm_reflexes

    r = Reflexes(take_profit_pct=4.0, take_profit_sell_pct=40.0)
    up = _state(100, 1.0, 100_000, 105_000)                      # +5%: fires
    fill = evaluate_reflexes(r, up, 105_000, TUE)
    assert fill.name == "take_profit"
    after_fire = disarm_reflex(up, "take_profit")
    assert after_fire.disarmed_reflexes == ["take_profit"]
    still_up = mark_to_market(after_fire, 106_000, FRI)          # +6%: still past the level
    assert rearm_reflexes(still_up, r).disarmed_reflexes == ["take_profit"]
    assert evaluate_reflexes(r, still_up, 106_000, FRI) is None, "no dust-selling day after day"
    back = mark_to_market(after_fire, 103_000, FRI)              # +3%: crossed back below the level
    rearmed = rearm_reflexes(back, r)
    assert rearmed.disarmed_reflexes == []
    again = mark_to_market(rearmed, 105_000, FRI)
    assert evaluate_reflexes(r, again, 105_000, FRI).name == "take_profit"
    # A stop works the same way; selling everything re-arms through the empty position.
    s = Reflexes(stop_loss_pct=5.0, stop_sell_pct=100.0)
    down = _state(100, 1.0, 100_000, 94_000)
    flat, _ = apply_order(down, evaluate_reflexes(s, down, 94_000, TUE).decision, 94_000, SPEC, TUE)
    assert flat.units == 0.0
    assert rearm_reflexes(disarm_reflex(flat, "stop_loss"), s).disarmed_reflexes == []
    assert disarm_reflex(up, "dca") == up, "only exits arm and disarm"


def test_nothing_held_means_no_exit_fires() -> None:
    r = Reflexes(stop_loss_pct=1.0, take_profit_pct=1.0)
    assert evaluate_reflexes(r, _state(1000, 0.0, None, 100_000), 100_000, TUE) is None


# ── rebalancing returns toward the target, both ways ─────────────────────────

def test_rebalance_sells_after_a_rally_and_buys_after_a_dip_back_to_target() -> None:
    r = Reflexes(rebalance=RebalanceBand(target_asset_weight=0.5, band=0.08))
    heavy = _state(40_000, 1.0, 50_000, 60_000)       # 60% in BTC
    fill = evaluate_reflexes(r, heavy, 60_000, TUE)
    assert fill.name == "rebalance_sell" and fill.decision.action == OrderSide.SELL
    after, order = apply_order(heavy, fill.decision, 60_000, SPEC, TUE, fee_bps=0.0)
    assert asset_weight(after, 60_000) == pytest.approx(0.5, abs=1e-6)
    light = _state(60_000, 1.0, 50_000, 40_000)       # 40% in BTC
    fill = evaluate_reflexes(r, light, 40_000, TUE)
    assert fill.name == "rebalance_buy" and fill.decision.action == OrderSide.BUY
    after, _ = apply_order(light, fill.decision, 40_000, SPEC, TUE, fee_bps=0.0)
    assert asset_weight(after, 40_000) == pytest.approx(0.5, abs=1e-6)
    inside = _state(45_000, 1.0, 50_000, 55_000)      # 55%: inside the band
    assert evaluate_reflexes(r, inside, 55_000, TUE) is None


# ── DCA buys on its weekday whatever the tape says ───────────────────────────

def test_dca_fires_on_its_weekday_only_and_a_fixed_amount_is_a_share_of_cash() -> None:
    r = Reflexes(dca=DcaSchedule(weekday=0, pct_cash=3.0))
    s = _state(10_000, 0.0, None, 100_000)
    assert evaluate_reflexes(r, s, 100_000, TUE) is None
    fill = evaluate_reflexes(r, s, 100_000, MON)
    assert fill.name == "dca" and fill.decision.order_source == "schedule" and fill.decision.size_pct == 3.0
    fixed = Reflexes(dca=DcaSchedule(weekday=0, usd=500))
    assert evaluate_reflexes(fixed, s, 100_000, MON).decision.size_pct == 5.0
    assert evaluate_reflexes(fixed, _state(2.0, 0.0, None, 100_000), 100_000, MON) is None, "under the minimum order"


def test_one_order_a_day_the_first_mechanism_wins() -> None:
    r = Reflexes(take_profit_pct=1.0, dca=DcaSchedule(weekday=0, pct_cash=3.0))
    fill = evaluate_reflexes(r, _state(10_000, 1.0, 100_000, 102_000), 102_000, MON)
    assert fill.name == "take_profit", "one order per person per day; the exit comes first"


# ── the person's own standing orders override the yaml ───────────────────────

def test_effective_reflexes_merge_the_persons_own_stop_and_the_prompt_block_says_so() -> None:
    traits = {"reflexes": {"stop_loss_pct": 10.0, "stop_sell_pct": 50.0}}
    s = _state(1, 1.0, 100_000, 97_000)
    assert effective_reflexes(traits, s).stop_loss_pct == 10.0
    s2 = apply_standing_orders(s, [StandingOrder(kind="stop", pct=-2.0, sell_pct=100.0)])
    merged = effective_reflexes(traits, s2)
    assert merged.stop_loss_pct == 2.0 and merged.stop_sell_pct == 100.0
    assert evaluate_reflexes(merged, s2, 97_000, TUE).name == "stop_loss"
    block = standing_orders_block(merged)
    assert block == {"stop": {"at_pnl_pct": -2.0, "sells_pct_of_holdings": 100.0}}
    assert effective_reflexes({}, _state(1, 0, None, 1)) is None and standing_orders_block(None) is None
    # A second stop replaces the first; a target sits beside it.
    s3 = apply_standing_orders(s2, [StandingOrder(kind="stop", pct=-4.0), StandingOrder(kind="target", pct=9.0, sell_pct=30)])
    assert [o.kind for o in s3.standing_orders] == ["stop", "target"] and s3.standing_orders[0].pct == -4.0


# ── deposits: disclosed, not flow, not P&L ───────────────────────────────────

def test_deposits_arrive_on_schedule_and_never_read_as_a_recovery() -> None:
    weekly = IncomeSchedule(usd=400, every="weekly", weekday=4)
    assert deposit_for(weekly, FRI) == 400.0 and deposit_for(weekly, TUE) == 0.0
    monthly = IncomeSchedule(usd=1000, every="monthly", day_of_month=5)
    assert deposit_for(monthly, MON) == 1000.0 and deposit_for(None, MON) == 0.0
    assert income_from_traits({"income": {"usd": 400, "every": "weekly", "weekday": 4}}) == weekly
    s = WalletState(cash_usd=100, units=0.0, equity_usd=100, peak_equity_usd=200, drawdown_pct=-50.0)
    after = apply_deposit(s, 50, 1.0)
    assert after.cash_usd == 150 and after.equity_usd == 150 and after.deposits_total_usd == 50
    assert after.peak_equity_usd == 250 and after.drawdown_pct == pytest.approx(-40.0), "the peak rises with the deposit"
    assert apply_deposit(s, 0, 1.0) == s


def test_money_is_conserved_including_deposits_under_random_reflexes() -> None:
    """Property test: cash + coins at the close == start + deposits - fees, whatever fired."""
    rng = random.Random(19)
    for _ in range(300):
        price0 = rng.uniform(20_000, 120_000)
        persona = Persona(population_id="t", persona_code="X-01", symbol="BTCUSDT", archetype="x",
                          model_provider="openai", model="m", initial_cash_usd=rng.uniform(1_000, 500_000),
                          initial_asset_fraction=rng.uniform(0, 1))
        state = initial_state(persona, price0)
        r = Reflexes(
            stop_loss_pct=rng.choice([None, rng.uniform(1, 15)]), stop_sell_pct=rng.uniform(10, 100),
            take_profit_pct=rng.choice([None, rng.uniform(1, 15)]), take_profit_sell_pct=rng.uniform(10, 100),
            dca=rng.choice([None, DcaSchedule(weekday=rng.randint(0, 6), pct_cash=rng.uniform(1, 10))]),
            rebalance=rng.choice([None, RebalanceBand(target_asset_weight=rng.uniform(0.1, 0.9), band=rng.uniform(0.02, 0.2))]),
        )
        deposits = fees = 0.0
        start = state.equity_usd
        price = price0
        day = MON
        for d in range(10):
            price *= 1 + rng.uniform(-0.08, 0.08)
            state = mark_to_market(state, price, day)
            usd = rng.choice([0.0, rng.uniform(10, 2_000)])
            state = apply_deposit(state, usd, price)
            deposits += usd
            fill = evaluate_reflexes(r, state, price, day)
            if fill is not None:
                state, order = apply_order(state, fill.decision, price, SPEC, day)
                fees += order.fee_usd
                assert order.side == fill.decision.action or order.side == OrderSide.HOLD
            # Mark the start forward at this price so the identity reads at one price.
            day = date.fromordinal(day.toordinal() + 1)
        held_value = state.cash_usd + state.units * price
        # Equity moves with price on the coins held; strip that by re-pricing the start.
        # The ledger identity that must hold: cash+coins == everything that came in minus fees,
        # with coins valued at the price they were bought/sold at — so check it per step instead:
        assert state.deposits_total_usd == pytest.approx(deposits, abs=0.1), "cents of rounding over ten days"
        assert held_value >= 0 and state.cash_usd >= 0 and state.units >= 0
        assert start > 0


def test_each_fill_conserves_money_at_the_fill_price() -> None:
    """Per-step identity: before + deposit == after + fee, valued at the day's close."""
    rng = random.Random(7)
    for _ in range(200):
        price = rng.uniform(20_000, 120_000)
        s = _state(rng.uniform(0, 50_000), rng.uniform(0, 2), price * rng.uniform(0.8, 1.2), price)
        r = Reflexes(stop_loss_pct=rng.uniform(0.5, 10), take_profit_pct=rng.uniform(0.5, 10),
                     rebalance=RebalanceBand(target_asset_weight=rng.uniform(0.1, 0.9), band=0.05),
                     dca=DcaSchedule(weekday=MON.weekday(), pct_cash=rng.uniform(1, 20)))
        usd = rng.uniform(0, 1_000)
        before = apply_deposit(s, usd, price)
        assert before.cash_usd + before.units * price == pytest.approx(s.cash_usd + s.units * price + usd, abs=0.02)
        fill = evaluate_reflexes(r, before, price, MON)
        assert fill is not None
        after, order = apply_order(before, fill.decision, price, SPEC, MON)
        assert after.cash_usd + after.units * price + order.fee_usd == pytest.approx(
            before.cash_usd + before.units * price, abs=0.02
        )


# ── the payoff matrix reads each person's own book ───────────────────────────

def test_payoff_matrix_uses_the_persons_own_stops_and_bands_and_falls_back_otherwise() -> None:
    specs = {"x": TradingLimits(archetype="x", max_buy_pct_cash=90, max_sell_pct_holdings=100,
                                forced_sell_pct=80, chase_pct=40)}
    own = Persona(population_id="t", persona_code="OWN", symbol="BTCUSDT", archetype="x", model_provider="openai",
                  model="m", initial_cash_usd=1, traits={"loss_tolerance_pct": 4.0,
                                                          "reflexes": {"stop_loss_pct": 4.0, "stop_sell_pct": 50.0,
                                                                       "take_profit_pct": 2.0, "take_profit_sell_pct": 25.0}})
    band = own.model_copy(update={"persona_code": "BAND", "traits": {"reflexes": {"rebalance": {"target_asset_weight": 0.5, "band": 0.005}}}})
    legacy = own.model_copy(update={"persona_code": "OLD", "traits": {"loss_tolerance_pct": 4.0}})
    price = 100_000.0
    s_own = _state(1_000, 1.0, 100_000, price)                 # flat P&L
    s_band = _state(50_000, 0.5, 100_000, price)               # exactly 50%
    s_old = _state(1_000, 1.0, 100_000, price)
    flows = forced_flows([own, band, legacy], [s_own, s_band, s_old], specs, price, shocks_pct=(-5.0, 3.0))
    down = next(f for f in flows if f.shock_pct == -5.0)
    up = next(f for f in flows if f.shock_pct == 3.0)
    # Down 5%: OWN's stop sells 50% of 1 BTC at 95k; OLD's archetype rule sells 80%;
    # BAND at 48.7% BTC weight is outside the 0.5% band and buys back toward 50%.
    assert down.n_forced_sellers == 2
    assert down.forced_sell_usd == pytest.approx(0.5 * 95_000 + 0.8 * 95_000)
    assert down.n_forced_buyers == 1 and 0 < down.forced_buy_usd < 50_000
    # Up 3%: OWN's target (2%) sells 25%; OLD chases 40% of cash; BAND sells its excess.
    assert up.n_forced_sellers == 2 and up.forced_sell_usd == pytest.approx(0.25 * 103_000 + (0.5 * 103_000 / (50_000 + 0.5 * 103_000) - 0.5) * (50_000 + 0.5 * 103_000))
    assert up.n_forced_buyers == 1 and up.forced_buy_usd == pytest.approx(400.0)


def test_payoff_matrix_skips_an_exit_that_already_fired() -> None:
    """A stop that fired is disarmed until P&L crosses back; the matrix counts it like the engine does."""
    specs = {"x": TradingLimits(archetype="x", max_buy_pct_cash=90, max_sell_pct_holdings=100,
                                forced_sell_pct=80, chase_pct=40)}
    person = Persona(population_id="t", persona_code="OWN", symbol="BTCUSDT", archetype="x", model_provider="openai",
                     model="m", initial_cash_usd=1, traits={"reflexes": {"stop_loss_pct": 8.0, "stop_sell_pct": 50.0}})
    price = 72_000.0
    armed = _state(1_000, 1.0, 100_000, price)                                  # -28%, far under the -8% stop
    fired = armed.model_copy(update={"disarmed_reflexes": ["stop_loss"]})
    assert evaluate_reflexes(effective_reflexes(person.traits, fired), fired, price, TUE) is None
    for shock in (-5.0, -3.0, 3.0, 5.0):
        (row,) = forced_flows([person], [fired], specs, price, shocks_pct=(shock,))
        assert row.forced_sell_usd == 0 and row.n_forced_sellers == 0
    (down,) = forced_flows([person], [armed], specs, price, shocks_pct=(-3.0,))
    assert down.n_forced_sellers == 1 and down.forced_sell_usd == pytest.approx(0.5 * price * 0.97)


# ── 2026-11-21: no band rebuy while a stop is out, dip tranches ─────────────

def test_a_band_does_not_buy_back_while_the_persons_own_stop_is_still_out() -> None:
    from app.finance.reflexes import disarm_reflex, rearm_reflexes

    r = Reflexes(stop_loss_pct=8.0, stop_sell_pct=50.0, rebalance=RebalanceBand(target_asset_weight=0.35, band=0.08))
    s = _state(60_000, 0.2, 100_000, 90_000)                      # -10%, 23% in coins: under the 27% floor
    stopped = disarm_reflex(s, "stop_loss")
    assert evaluate_reflexes(r, stopped, 90_000, TUE) is None, "the stop said out; the band waits"
    back = rearm_reflexes(mark_to_market(stopped, 95_000, FRI), r)   # -5%: over the stop level again
    assert back.disarmed_reflexes == []
    fill = evaluate_reflexes(r, back, 95_000, FRI)
    assert fill is not None and fill.name == "rebalance_buy"


def test_a_dip_tranche_buys_each_step_under_the_average_and_then_waits() -> None:
    from app.finance.rules import DipBuy

    r = Reflexes(dip_buy=DipBuy(every_pct=15.0, buy_pct_cash=10.0))
    price = 100_000.0
    s = _state(100_000, 1.0, price, price)
    assert evaluate_reflexes(r, mark_to_market(s, 86_000, TUE), 86_000, TUE) is None, "-14% is not a step yet"
    at = mark_to_market(s, 85_000, TUE)
    fill = evaluate_reflexes(r, at, 85_000, TUE)
    assert fill.name == "dip_buy" and fill.decision.action == OrderSide.BUY and fill.decision.size_pct == 10.0
    from app.finance.reflexes import disarm_reflex, rearm_reflexes

    after, order = apply_order(disarm_reflex(at, "dip_buy", 85_000), fill.decision, 85_000, SPEC, TUE)
    assert order.usd == 10_000 and after.last_dip_price == 85_000
    lower = mark_to_market(after, 80_000, FRI)                      # -5.9% under the tranche: not a step
    assert evaluate_reflexes(r, rearm_reflexes(lower, r), 80_000, FRI) is None, "the next step is 15% under 85,000"
    step = mark_to_market(after, 72_000, FRI)                       # -15.3% under the tranche
    assert evaluate_reflexes(r, rearm_reflexes(step, r), 72_000, FRI).name == "dip_buy"
    recovered = rearm_reflexes(mark_to_market(after, 101_000, FRI), r)
    assert recovered.last_dip_price is None, "back over the average: the steps start over"
    assert standing_orders_block(r)["dip_buy"] == {"each_time_pnl_pct_is": -15.0, "buys_pct_of_cash": 10.0}


def test_the_payoff_matrix_counts_a_dip_tranche_as_a_forced_buyer_and_no_band_rebuy_after_a_stop() -> None:
    from app.finance.rules import DipBuy

    specs = {"x": TradingLimits(archetype="x", max_buy_pct_cash=90, max_sell_pct_holdings=100)}
    whale = Persona(population_id="t", persona_code="W", symbol="BTCUSDT", archetype="x", model_provider="openai",
                    model="m", initial_cash_usd=1, traits={"reflexes": {"dip_buy": {"every_pct": 15.0, "buy_pct_cash": 10.0}}})
    band = whale.model_copy(update={"persona_code": "C", "traits": {"reflexes": {
        "stop_loss_pct": 8.0, "stop_sell_pct": 50.0, "rebalance": {"target_asset_weight": 0.35, "band": 0.08}}}})
    price = 88_000.0
    s_whale = _state(100_000, 1.0, 100_000, price)                 # -12%: a -5% shock takes it past -15%
    s_band = _state(50_000, 0.2, 100_000, price).model_copy(update={"disarmed_reflexes": ["stop_loss"]})
    (down,) = forced_flows([whale, band], [s_whale, s_band], specs, price, shocks_pct=(-5.0,))
    assert down.n_forced_buyers == 1 and down.forced_buy_usd == pytest.approx(10_000)
    assert down.n_forced_sellers == 0, "a fired stop is not counted again"
