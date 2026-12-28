"""The passive wallet that keeps the crowd's average share of the coin — free tier, pure."""
from __future__ import annotations

from datetime import date, datetime, timedelta

import pytest

from app.crowd.models import CrowdRunRecord
from app.evaluation.crowd_record import evaluate_crowd
from app.evaluation.exposure import exposure_matches
from app.finance.models import MarketMakerBook, Order, OrderSide, WalletState
from app.people.models import PersonaDayRecord, PersonaDecision

pytestmark = pytest.mark.free
POP, SYM = "test-pop", "BTCUSDT"
D0 = date(2026, 10, 1)


def _wallet(cash: float, units: float, close: float) -> WalletState:
    return WalletState(cash_usd=cash, units=units, equity_usd=cash + units * close)


def _crowd(closes, units_after, *, modes=None, deposits=None, start=(500.0, 5.0)):
    """One person who ends each day with ``units_after`` coins, trading at the close without fees."""
    cash, units = start
    runs, days = [], []
    for i, (close, target) in enumerate(zip(closes, units_after)):
        d = D0 + timedelta(days=i)
        run = CrowdRunRecord(
            population_id=POP, symbol=SYM, simulation_date=d, generated_at=datetime(d.year, d.month, d.day, 3),
            mode=(modes or ["live"] * len(closes))[i], close=close, verdict="neutral", verdict_margin=0.0,
            market_maker=MarketMakerBook(),
        )
        deposit = (deposits or [0.0] * len(closes))[i]
        before = _wallet(cash + deposit, units, close)
        cash, units = cash + deposit - (target - units) * close, target
        runs.append(run)
        days.append(PersonaDayRecord(
            run_id=run.run_id, population_id=POP, persona_code="A-01", symbol=SYM, simulation_date=d, archetype="a", model="m",
            state_before=before, decision=PersonaDecision(trigger="t", action=OrderSide.HOLD),
            order=Order(side=OrderSide.HOLD, usd=0.0, price=close), state_after=_wallet(cash, units, close), deposit_usd=deposit,
        ))
    return runs, days


def test_one_move_without_trades_leaves_nothing_between_the_crowd_and_the_passive_wallet() -> None:
    [m] = exposure_matches(*_crowd([100.0, 80.0], [5.0, 5.0]))
    assert (m.scope, m.n_moves, m.avg_asset_share) == ("all", 1, 0.5)
    assert m.crowd_pnl_pct == m.matched_pnl_pct == pytest.approx(-10.0)


def test_leaving_before_the_fall_beats_the_same_average_share() -> None:
    # Shares held into the two moves: 50% (flat), then 0% (a 20% fall). The average is 25%.
    [m] = exposure_matches(*_crowd([100.0, 100.0, 80.0], [5.0, 0.0, 0.0]))
    assert m.avg_asset_share == 0.25
    assert m.crowd_pnl_pct == pytest.approx(0.0)
    assert m.matched_pnl_pct == pytest.approx(-5.0)


def test_deposits_reach_both_wallets_on_the_same_day_and_are_no_gain() -> None:
    # 1000 to start, 500 on the first day and 300 on the second; the price never moves.
    [m] = exposure_matches(*_crowd([100.0, 100.0, 100.0], [5.0, 5.0, 5.0], deposits=[500.0, 300.0, 0.0]))
    assert (m.start_equity_usd, m.deposits_usd) == (1000.0, 800.0)
    assert m.crowd_pnl_pct == m.matched_pnl_pct == 0.0
    # The money that arrived is exposed from its own day on: (1000 + 500) at one third, one 30% fall.
    [m] = exposure_matches(*_crowd([100.0, 70.0], [5.0, 5.0], deposits=[500.0, 0.0]))
    assert m.crowd_pnl_pct == pytest.approx(-15.0)
    assert m.matched_pnl_pct == pytest.approx(-15.0, abs=0.001)


def test_replayed_and_live_days_are_scored_apart_and_share_no_move() -> None:
    closes = [100.0, 90.0, 90.0, 99.0]
    runs, days = _crowd(closes, [5.0] * 4, modes=["replay", "replay", "live", "live"], deposits=[0.0, 0.0, 50.0, 0.0])
    whole, replay, live = exposure_matches(runs, days)
    assert [m.scope for m in (whole, replay, live)] == ["all", "replay", "live"]
    assert (replay.first_day, replay.last_day, replay.n_moves) == (D0, D0 + timedelta(days=1), 2)
    assert (live.first_day, live.last_day, live.n_moves) == (D0 + timedelta(days=2), D0 + timedelta(days=3), 1)
    assert replay.n_moves + live.n_moves == whole.n_moves
    # Dollars add up: the live stretch starts where the replay ended, before the new deposit.
    gain = [m.crowd_pnl_pct / 100 * m.start_equity_usd for m in (whole, replay, live)]
    assert gain[0] == pytest.approx(gain[1] + gain[2], abs=0.1)
    assert live.start_equity_usd == pytest.approx(replay.start_equity_usd + gain[1], abs=0.1)
    assert (replay.deposits_usd, live.deposits_usd) == (0.0, 50.0)


def test_a_mode_broken_up_by_the_other_is_left_out() -> None:
    runs, days = _crowd([100.0] * 4, [5.0] * 4, modes=["live", "replay", "live", "live"])
    assert [m.scope for m in exposure_matches(runs, days)] == ["all", "replay"]


def test_the_record_carries_it_with_its_own_pnl_and_needs_two_days() -> None:
    runs, days = _crowd([100.0, 80.0, 88.0], [5.0, 3.0, 3.0])
    record = evaluate_crowd(runs, days, [])
    assert record.exposure[0].crowd_pnl_pct == record.crowd_pnl_pct
    runs, days = _crowd([100.0], [5.0])
    assert evaluate_crowd(runs, days, []).exposure == []
