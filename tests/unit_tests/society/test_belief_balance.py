"""The society belief roll-up and its BTC wrapper (plan 020 stage A) — free tier."""
from __future__ import annotations

from core.crowd.aggregate import belief_balance as btc_belief_balance
from core.crowd.models import PersonaState
from core.society import BeliefRow, belief_balance

KEYS = {
    "heads_bullish", "heads_bearish", "heads_unclear", "heads_no_read",
    "belief_balance_heads", "belief_balance", "pent_up_buy_usd", "pent_up_sell_usd",
}


def _state(cash: float, btc: float, price: float = 50_000.0) -> PersonaState:
    return PersonaState(cash_usd=cash, btc_units=btc, equity_usd=cash + btc * price)


def _crowd() -> list[tuple[str | None, PersonaState, bool, bool]]:
    return [
        ("bullish", _state(5.0, 2.0), False, True),          # all-in bull: pent up
        ("bullish", _state(30_000.0, 0.1), True, True),
        ("bearish", _state(40_000.0, 0.0), True, False),     # coinless bear: pent up
        ("bearish", _state(1_000.0, 0.5), True, True),
        ("unclear", _state(12_345.67, 0.03), True, True),
        (None, _state(7.0, 0.0), True, False),               # asleep / no read
    ]


def test_btc_wrapper_and_generic_agree_on_a_hand_built_crowd() -> None:
    rows = _crowd()
    generic = belief_balance([
        BeliefRow(read=r, weight=s.equity_usd, can_act_for=b, can_act_against=c,
                  blocked_for_amount=s.equity_usd, blocked_against_amount=s.cash_usd)
        for r, s, b, c in rows
    ])
    btc = btc_belief_balance(rows)
    assert set(btc) == KEYS
    assert btc == generic
    assert (btc["heads_bullish"], btc["heads_bearish"], btc["heads_unclear"], btc["heads_no_read"]) == (2, 2, 1, 1)
    assert btc["pent_up_buy_usd"] == 100_005.0 and btc["pent_up_sell_usd"] == 40_000.0


def test_a_wallet_less_crowd_gets_its_head_balance_and_nothing_pent_up() -> None:
    out = belief_balance([
        BeliefRow(read="bullish"), BeliefRow(read="bullish"), BeliefRow(read="bearish"),
        BeliefRow(read="unclear"), BeliefRow(read=None), BeliefRow(read="nonsense"),
    ])
    assert (out["heads_bullish"], out["heads_bearish"], out["heads_unclear"], out["heads_no_read"]) == (2, 1, 1, 2)
    assert out["belief_balance_heads"] == 0.25
    assert out["belief_balance"] == out["belief_balance_heads"]
    assert out["pent_up_buy_usd"] is None and out["pent_up_sell_usd"] is None


def test_nobody_read_means_every_statistic_is_none() -> None:
    out = belief_balance([BeliefRow(read=None), BeliefRow(read=None, weight=10.0, blocked_for_amount=10.0)])
    assert out["heads_no_read"] == 2
    for key in ("belief_balance_heads", "belief_balance", "pent_up_buy_usd", "pent_up_sell_usd"):
        assert out[key] is None, key
    assert belief_balance([])["belief_balance"] is None
    btc = btc_belief_balance([(None, _state(1.0, 0.0), True, True)])
    assert btc["belief_balance"] is None and btc["pent_up_buy_usd"] is None and btc["pent_up_sell_usd"] is None


def test_reads_with_amounts_and_nobody_blocked_is_zero_not_none() -> None:
    rows = [("bullish", _state(100.0, 0.01), True, True), ("bearish", _state(200.0, 0.0), True, True)]
    btc = btc_belief_balance(rows)
    assert btc["pent_up_buy_usd"] == 0.0 and btc["pent_up_sell_usd"] == 0.0
    generic = belief_balance([BeliefRow(read="bullish", weight=1.0, blocked_for_amount=1.0, blocked_against_amount=1.0)])
    assert generic["pent_up_buy_usd"] == 0.0 and generic["pent_up_sell_usd"] == 0.0


def test_zero_weight_readers_give_no_weighted_balance() -> None:
    out = belief_balance([BeliefRow(read="bullish", weight=0.0)])
    assert out["belief_balance_heads"] == 1.0 and out["belief_balance"] is None
