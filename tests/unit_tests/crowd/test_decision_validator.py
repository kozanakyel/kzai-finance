"""The grounding validator and the belief balance (plan 019 stage 3) — free tier, pure."""
from __future__ import annotations

import pytest

from ai.crowd.validator import (
    check_evidence,
    ungrounded_hold,
    validate_decision,
)
from ai.society.grounding import input_numbers
from core.crowd import belief_balance
from core.crowd.models import OrderSide, PersonaState

pytestmark = pytest.mark.free

PAYLOAD = {
    "me": {"code": "CAUT-04", "sizes": {"buy": {"light": 3, "normal": 6, "heavy": 9}, "sell": {"light": 6, "normal": 12, "heavy": 20}},
           "friends": {"FOMO-03": "younger brother"}, "loss_tolerance_pct": 10.7},
    "market": {"close": 112345.67, "price_change_24h_pct": -2.4, "rsi": 61.23, "volatility": 3.1},
    "sentiment": {"overall": 0.07, "fed": -0.7},
    "my_pages": {"regulatory_political": "The regulator files suit against a major exchange over unregistered securities; a hearing is set for 14 October."},
    "feed": [{"from": "FOMO-03", "text": "+3.1% and the timeline is green again. Adding."}],
    "wallet": {"cash_usd": 74421.21, "btc_units": 0.4, "unrealized_pnl_pct": 1.8},
    "my_standing_orders": {"stop": {"at_pnl_pct": -10.7, "sells_pct_of_holdings": 50.0}},
    "my_experience": None,
    "my_journal": ["Watching the regulatory column."],
    "tool_results": None,
}


def _answer(**over):
    base = {
        "evidence": [
            {"source": "my_pages.regulatory_political", "quote": "regulator files suit against a major exchange"},
            {"source": "market.price_change_24h_pct", "value": -2.4},
        ],
        "read": "bearish", "read_note": "A filing is concrete.", "action": "SELL", "conviction": "normal",
        "post": "Trimmed. A filing is not a rumour.", "dms": [{"to": "FOMO-03", "text": "Read the suit before you add."}],
        "journal": "Down 2.4% on a concrete filing; I trim 12% and keep the rest.",
    }
    base.update(over)
    return base


def test_a_grounded_answer_becomes_a_sized_decision() -> None:
    r = validate_decision(_answer(), PAYLOAD, PAYLOAD["me"]["sizes"])
    assert r.ok and r.notes == []
    d = r.decision
    assert d.action == OrderSide.SELL and d.size_pct == 12.0 and d.conviction == "normal"
    assert d.read == "bearish" and d.grounding_ok is True and d.trigger == "judgement" and d.prompt_version == "019"
    assert [e.source for e in d.evidence] == ["my_pages.regulatory_political", "market.price_change_24h_pct"]
    assert d.evidence[1].value == -2.4 and d.post.startswith("Trimmed") and d.dms[0].to == "FOMO-03"


def test_an_invented_quote_or_number_is_a_hard_failure() -> None:
    r = validate_decision(_answer(evidence=[{"source": "my_pages.regulatory_political", "quote": "exchange shuts down withdrawals"}]), PAYLOAD, None)
    assert not r.ok and "quote is not in my_pages.regulatory_political" in r.errors[0]
    r = validate_decision(_answer(evidence=[{"source": "market.rsi", "value": 72.0}]), PAYLOAD, None)
    assert not r.ok and "the input says 61.23" in r.errors[0]
    r = validate_decision(_answer(evidence=[{"source": "my_pages.macro_economic", "quote": "Fed signals patience today"}]), PAYLOAD, None)
    assert not r.ok and "not in the input" in r.errors[0]
    r = validate_decision(_answer(evidence=[]), PAYLOAD, None)
    assert r.errors == ["no evidence given"]
    assert r.decision.grounding_ok is False


def test_rounding_matches_but_closeness_does_not() -> None:
    kept, errors = check_evidence([{"source": "market.rsi", "value": 61.2}, {"source": "market.close", "value": "112,346"},
                                   {"source": "wallet.cash_usd", "value": 74421}], PAYLOAD)
    assert errors == [] and len(kept) == 3
    kept, errors = check_evidence([{"source": "market.rsi", "value": 61.9}], PAYLOAD)
    assert kept == [] and errors
    # Quotes are matched after whitespace and quote-mark normalisation, case-insensitively.
    kept, errors = check_evidence([{"source": "feed[0]", "quote": "The Timeline is  green again"}], PAYLOAD)
    assert errors == [] and kept[0].source == "feed.0", "sources are normalised to dotted paths"
    kept, errors = check_evidence([{"source": "feed", "quote": "short"}], PAYLOAD)
    assert "too short" in errors[0]


def test_sloppy_but_true_evidence_forms_are_accepted() -> None:
    """What the real models did on 2026-10-02: numbers under quote, a block as the
    source, angle brackets, a dict value, an elided quote. True content passes; a wrong
    number or an invented sentence still fails."""
    kept, errors = check_evidence([
        {"source": "market", "quote": "close 112345.67, 24h -2.4%"},
        {"source": "market.<rsi>", "value": 61.2},
        {"source": "market", "value": {"close": 112345.67, "rsi": 61.23}},
        {"source": "wallet.cash_usd", "quote": "74421.21"},
        {"source": "market.regulatory_political", "quote": "files suit ... hearing is set for 14 October"},
        {"source": "my_pages[\"regulatory_political\"]", "quote": "The regulator files suit against a major exchange over unregistered securities"},
    ], PAYLOAD)
    assert errors == [], errors
    assert kept[1].source == "market.rsi" and kept[1].value == 61.2
    assert kept[3].value == 74421.21 and kept[4].source == "market.regulatory_political"
    kept, errors = check_evidence([{"source": "market", "quote": "close 99,000"}], PAYLOAD)
    assert errors and "not in that block" in errors[0]
    kept, errors = check_evidence([{"source": "market.regulatory_political", "quote": "exchange halts ... withdrawals"}], PAYLOAD)
    assert errors and "quote is not in" in errors[0]
    kept, errors = check_evidence([{"source": "market", "value": {"close": 112345.67, "rsi": 70.0}}], PAYLOAD)
    assert errors and "70.0" in errors[0]


def test_posts_and_messages_with_invented_numbers_are_dropped_not_fatal() -> None:
    r = validate_decision(_answer(post="BTC to 150,000 by Friday", dms=[{"to": "FOMO-03", "text": "You are down 40% on 3x."},
                                                                            {"to": "WHALE-01", "text": "hi"}]), PAYLOAD, PAYLOAD["me"]["sizes"])
    assert r.ok, r.errors
    assert r.decision.post is None and r.decision.dms == []
    assert any("post dropped" in n for n in r.notes) and any("not a friend" in n for n in r.notes)
    assert any("dm to FOMO-03 dropped" in n for n in r.notes)
    # A number that is in the input (the 24h move, the stop level) is fine.
    r = validate_decision(_answer(post="Down 2.4% today; my stop sits at -10.7%."), PAYLOAD, None)
    assert r.decision.post is not None


def test_hold_is_unsized_and_conviction_defaults_light_and_standing_orders_parse() -> None:
    r = validate_decision(_answer(action="HOLD", conviction="heavy", standing_orders=[{"kind": "stop", "pct": 6, "sell_pct": 50},
                                                                                       {"kind": "target", "pct": -9}, {"kind": "trail"}]),
                          PAYLOAD, PAYLOAD["me"]["sizes"])
    assert r.ok and r.decision.size_pct == 0.0 and r.decision.conviction == "light"
    assert [(o.kind, o.pct, o.sell_pct) for o in r.decision.standing_orders] == [("stop", -6.0, 50.0), ("target", 9.0, 100.0)]
    assert any("standing order dropped" in n for n in r.notes)
    r = validate_decision(_answer(action="BUY", conviction="heavy"), PAYLOAD, PAYLOAD["me"]["sizes"])
    assert r.decision.size_pct == 9.0
    r = validate_decision(_answer(action="BUY"), PAYLOAD, None)
    assert r.decision.size_pct == 0.0 and any("no size table" in n for n in r.notes)
    r = validate_decision(_answer(action="SHORT", read="meh"), PAYLOAD, None)
    assert "unknown action 'SHORT'" in r.errors[0] and any("read must be" in e for e in r.errors)


def test_input_numbers_include_the_ones_written_in_pages_and_ungrounded_hold_is_flagged() -> None:
    numbers = input_numbers(PAYLOAD)
    assert 14.0 in numbers and 61.23 in numbers and 3.1 in numbers and 74421.21 in numbers
    hold = ungrounded_hold("quote is not in my_pages.x")
    assert hold.is_fallback and hold.action == OrderSide.HOLD and hold.fallback_reason.startswith("ungrounded: ")
    assert hold.grounding_ok is False and hold.trigger == "judgement"


def test_belief_balance_is_equity_weighted_nullable_and_counts_pent_up_money() -> None:
    bull_rich = PersonaState(cash_usd=5.0, btc_units=1.0, equity_usd=100_005.0)      # all-in bull
    bear_cash = PersonaState(cash_usd=50_000.0, btc_units=0.0, equity_usd=50_000.0)  # coinless bear
    unclear = PersonaState(cash_usd=10_000.0, btc_units=0.1, equity_usd=20_000.0)
    silent = PersonaState(cash_usd=1.0, btc_units=0.0, equity_usd=1.0)
    out = belief_balance([("bullish", bull_rich, False, True), ("bearish", bear_cash, True, False),
                          ("unclear", unclear, True, True), (None, silent, True, False)])
    assert (out["heads_bullish"], out["heads_bearish"], out["heads_unclear"], out["heads_no_read"]) == (1, 1, 1, 1)
    assert out["belief_balance_heads"] == 0.0
    assert out["belief_balance"] == pytest.approx((100_005 - 50_000) / 170_005, abs=1e-4)
    assert out["pent_up_buy_usd"] == 100_005.0 and out["pent_up_sell_usd"] == 50_000.0
    empty = belief_balance([(None, silent, True, True)])
    assert empty["belief_balance"] is None and empty["pent_up_buy_usd"] is None and empty["heads_no_read"] == 1
