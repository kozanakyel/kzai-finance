"""Checklist audit (plan 019 stage 0) — free tier, pure.

The rule table must say exactly what the persona prompts say, or the
"rule-reproducibility" number measures our own transcription error.
"""
from __future__ import annotations

import re
from datetime import date, datetime
from uuid import uuid4

import pytest

from ai.evaluation.checklist_audit import (
    CURRENT_RULE_VERSION,
    RULE_018_FROM,
    TRIGGER_NAMES,
    audit_decision,
    audit_run,
    chatter_flags,
    checklist_outcome,
    rule_version_for,
)
from ai.prompts.simulation.persona_prompts import PERSONA_SYSTEM_PROMPTS
from core.domain.crowd import OrderSide

BUY, SELL, HOLD = OrderSide.BUY, OrderSide.SELL, OrderSide.HOLD


def _payload(
    c24=0.05, c7=-0.8, rsi=57.8, vol=3.2,
    overall=0.04, trader=0.6, fed=-0.75, politics=-0.45,
    btc=0.5, pnl=5.0, cash=10_000.0, regret=False,
    me=None, chatter=None, pages=True,
) -> dict:
    """Defaults are 2026-09-30, the fourth all-HOLD day in a row."""
    return {
        "me": {"loss_tolerance_pct": 6.0, "cooling_off": False, **(me or {})},
        "market": {"price_change_24h_pct": c24, "price_change_7d_pct": c7, "rsi": rsi, "volatility": vol},
        "sentiment": {"overall": overall, "trader": trader, "bitcoin": 0.6, "fed": fed, "politics": politics},
        "my_pages": {"regulatory_political": "A hearing is scheduled."} if pages else None,
        "social": {"whale_alert": None, "retail_chatter": chatter} if chatter is not None else None,
        "wallet": {"cash_usd": cash, "btc_units": btc, "unrealized_pnl_pct": pnl if btc else None,
                   "regret_flag": regret},
        "my_journal": [],
    }


def _strict(archetype, payload, version=CURRENT_RULE_VERSION):
    return checklist_outcome(archetype, payload, version)[0]


def test_trigger_names_match_the_prompt_text() -> None:
    """Every trigger the current prompt lists, in order, is in the rule table."""
    for archetype, prompt in PERSONA_SYSTEM_PROMPTS.items():
        block = prompt.split("TRIGGERS (in priority order", 1)[1].split("Otherwise HOLD", 1)[0]
        listed = re.findall(r'^\d+\. "([a-z_]+)"', block, flags=re.M)
        assert listed, archetype
        assert tuple(dict.fromkeys(TRIGGER_NAMES[CURRENT_RULE_VERSION][archetype])) == tuple(listed), archetype


def test_a_quiet_day_fires_nothing_for_anyone() -> None:
    """2026-09-30: +0.05% on the day, -0.81% on the week. Every archetype holds."""
    for archetype in PERSONA_SYSTEM_PROMPTS:
        strict, alt = checklist_outcome(archetype, _payload(me={"chase_min_move_pct": 0.4, "take_profit_pct": 6}))
        assert strict == ("none", HOLD), archetype
        assert alt is None, archetype


def test_fomo_015_chases_on_mood_alone_and_018_needs_a_move() -> None:
    p = _payload(c24=0.2, trader=0.6, me={"chase_sentiment": 0.5, "chase_min_move_pct": 0.8})
    assert _strict("fomo_trader", p, "015") == ("momentum_chase", BUY)
    assert _strict("fomo_trader", p, "018") == ("none", HOLD)
    moved = _payload(c24=1.0, trader=0.6, me={"chase_sentiment": 0.5, "chase_min_move_pct": 0.8})
    assert _strict("fomo_trader", moved, "018") == ("momentum_chase", BUY)


def test_fomo_018_takes_profit_only_on_a_flat_or_red_day() -> None:
    me = {"take_profit_pct": 4.7, "chase_min_move_pct": 0.66}
    assert _strict("fomo_trader", _payload(c24=-1.19, pnl=4.99, me=me)) == ("take_profit", SELL)
    assert _strict("fomo_trader", _payload(c24=0.05, pnl=4.99, me=me)) == ("none", HOLD)


def test_capitulation_outranks_the_chase() -> None:
    """The 2026-09-15 conflict: underwater on a down day while trader mood is high."""
    p = _payload(c24=-3.8, trader=0.45, pnl=-6.8, me={"loss_tolerance_pct": 4.0})
    assert _strict("fomo_trader", p, "015") == ("capitulation", SELL)


def test_cautious_alarm_is_judgement_only_without_a_sentiment_alarm() -> None:
    assert _strict("cautious_investor", _payload(vol=6.38, fed=-0.65, pnl=2)) == ("risk_alarm_trim", SELL)
    strict, alt = checklist_outcome("cautious_investor", _payload(vol=5.0, fed=0.0, politics=0.0, pnl=2))
    assert strict == ("none", HOLD) and alt == ("risk_alarm_trim", SELL)
    strict, alt = checklist_outcome("cautious_investor", _payload(vol=5.0, fed=0.0, politics=0.0, pnl=2, pages=False))
    assert strict == ("none", HOLD) and alt is None


def test_a_missing_rsi_cannot_fire_a_trigger_that_needs_it() -> None:
    p = _payload(c24=-1.0, c7=3.0, rsi=None)
    assert _strict("methodical_investor", p) == ("none", HOLD)
    assert _strict("methodical_investor", _payload(c24=-1.0, c7=3.0, rsi=60)) == ("pullback_in_uptrend", BUY)


def test_panic_headline_shock_needs_a_position_a_red_day_and_a_paper() -> None:
    strict, alt = checklist_outcome("panic_seller", _payload(c24=-1.2))
    assert strict == ("none", HOLD) and alt == ("headline_shock", SELL)
    assert checklist_outcome("panic_seller", _payload(c24=-1.2, btc=0))[1] is None
    assert checklist_outcome("panic_seller", _payload(c24=-1.2, pages=False))[1] is None
    assert _strict("panic_seller", _payload(c24=-3.0)) == ("red_day_flinch", SELL)


def test_whale_fades_retail_only_when_chatter_says_most_bought() -> None:
    chatter = "most fomo traders bought yesterday (9 of 9); speculators were mixed yesterday (1 bought, 0 sold, 4 held of 5)"
    strict, alt = checklist_outcome("whale_accumulator", _payload(c24=6.04, c7=7.0, chatter=chatter))
    assert strict == ("none", HOLD) and alt == ("fade_retail", SELL)
    quiet = "fomo traders were mixed yesterday (4 bought, 0 sold, 5 held of 9)"
    assert checklist_outcome("whale_accumulator", _payload(c24=6.04, c7=7.0, chatter=quiet))[1] is None


def test_chatter_flags_read_the_line_social_for_writes() -> None:
    assert chatter_flags(None) == (False, False)
    assert chatter_flags("most fomo traders bought yesterday (8 of 9)") == (True, False)
    assert chatter_flags("panic sellers were mixed yesterday (0 bought, 1 sold, 2 held of 3); most cautious investors sold yesterday (7 of 11)") == (False, True)


def test_speculator_take_profit_and_stop_come_before_the_breakout() -> None:
    assert _strict("speculator", _payload(c24=4.0, rsi=60, pnl=9.0)) == ("take_profit", SELL)
    assert _strict("speculator", _payload(c24=4.0, rsi=60, pnl=-4.0, me={"loss_tolerance_pct": 3.0})) == ("stop_out", SELL)
    assert _strict("speculator", _payload(c24=4.0, rsi=60, btc=0)) == ("breakout", BUY)


def test_rule_version_switches_at_the_plan_018_commit() -> None:
    assert rule_version_for(datetime(2026, 9, 30, 15, 28)) == "015"
    assert rule_version_for(RULE_018_FROM) == "018"
    with pytest.raises(ValueError):
        checklist_outcome("fomo_trader", _payload(), "999")


def test_audit_decision_matches_either_reading_and_skips_fallbacks() -> None:
    p = _payload(c24=-1.2)
    shock = audit_decision("PANIC-02", "panic_seller", "m", p, "headline_shock", SELL, False, True, True)
    assert shock.match is True and shock.alt_trigger == "headline_shock"
    held = audit_decision("PANIC-01", "panic_seller", "m", p, "none", HOLD, False, True, True)
    assert held.match is True
    off = audit_decision("PANIC-03", "panic_seller", "m", p, "relief_rebuy", BUY, False, True, True)
    assert off.match is False
    failed = audit_decision("PANIC-03", "panic_seller", "m", p, "none", HOLD, True, True, True)
    assert failed.match is None


def test_audit_run_never_invents_a_share() -> None:
    run_id = uuid4()
    empty = audit_run(run_id, "pop", "BTCUSDT", date(2026, 9, 30), [], 0.0, 0.0)
    assert empty.match_share is None and empty.cash_share is None and empty.n_evaluated == 0
    assert empty.summary() == "rule check: no decision evaluated · checklist 018"

    p = _payload()
    items = [
        audit_decision("FOMO-02", "fomo_trader", "m", p, "momentum_chase", BUY, False, False, True, "015"),
        audit_decision("CAUT-01", "cautious_investor", "m", p, "none", HOLD, False, True, True, "015"),
        audit_decision("CAUT-02", "cautious_investor", "m", p, "none", HOLD, True, True, False, "015"),
    ]
    a = audit_run(run_id, "pop", "BTCUSDT", date(2026, 9, 30), items, 2_500.0, 10_000.0, "015")
    assert (a.n_evaluated, a.n_match, a.match_share) == (2, 2, 1.0)
    assert a.n_rule_trades == 1 and a.n_llm_trades == 1     # the broke FOMO trader's BUY
    assert (a.n_can_buy, a.n_can_sell) == (2, 2)
    assert a.cash_share == 0.25 and a.rule_version == "015" and a.n_people == 3
    assert a.summary() == (
        "rule table reproduces 2/2 decisions (100%) · checklist 015 · could buy 2/3 · "
        "could sell 2/3 · cash 25% of equity"
    )
