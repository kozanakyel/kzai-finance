"""Attention, boredom and message routing — free tier, pure."""
from __future__ import annotations

from datetime import date

import pytest

from app.crowd.attention import is_bored, look_probability, looks_today
from app.society.messages import build_feed, group_members, messages_from_decision, top_posts
from app.finance.models import OrderSide, WalletState
from app.people.models import PersonaDecision
from app.people.models import DirectMessage
from app.society.models import Attention, PersonaMessage, Social

pytestmark = pytest.mark.free
DAY = date(2026, 10, 6)


def _state(pnl=None, streak=0, quiet=0):
    return WalletState(cash_usd=100.0, units=0.1, equity_usd=100.0, unrealized_pnl_pct=pnl,
                        losing_streak=streak, days_since_trade=quiet)


def test_probability_rises_on_a_big_move_a_loss_or_boredom_and_is_one_without_a_block() -> None:
    att = Attention(base=0.3, big_move=0.9, move_pct=3.0)
    traits = {"patience_days": 5}
    assert look_probability(att, _state(pnl=2.0), 1.0, traits) == 0.3
    assert look_probability(att, _state(pnl=2.0), 3.5, traits) == 0.9
    assert look_probability(att, _state(pnl=-1.0), 0.1, traits) == 0.9
    assert look_probability(att, _state(pnl=1.0, streak=2), 0.1, traits) == 0.9
    assert look_probability(att, _state(pnl=1.0, quiet=5), 0.1, traits) == 0.9 and is_bored(_state(quiet=5), traits)
    assert not is_bored(_state(quiet=4), traits) and not is_bored(_state(quiet=99), {})
    assert look_probability(None, _state(), 0.0, {}) == 1.0


def test_the_draw_is_seeded_per_person_and_day_and_matches_its_probability() -> None:
    att = Attention(base=0.4, big_move=0.9)
    a = [looks_today("crowd-v2", "CAUT-07", date(2026, 10, d), att, _state(pnl=1.0), 0.5, {}) for d in range(1, 29)]
    b = [looks_today("crowd-v2", "CAUT-07", date(2026, 10, d), att, _state(pnl=1.0), 0.5, {}) for d in range(1, 29)]
    assert a == b, "a replay wakes the same people"
    c = [looks_today("crowd-v2", "CAUT-08", date(2026, 10, d), att, _state(pnl=1.0), 0.5, {}) for d in range(1, 29)]
    assert a != c, "a different person draws differently"
    share = sum(looks_today("crowd-v2", f"P-{i:03d}", DAY, att, _state(pnl=1.0), 0.5, {}) for i in range(2000)) / 2000
    assert 0.35 < share < 0.45
    assert looks_today("x", "y", DAY, Attention(base=1.0, big_move=1.0), _state(), 0.0, {}) is True
    assert looks_today("x", "y", DAY, Attention(base=0.0, big_move=0.0), _state(pnl=1.0), 0.0, {}) is False


def test_messages_from_a_decision_only_reach_friends_and_the_feed_follows_the_graph() -> None:
    decision = PersonaDecision(action=OrderSide.BUY, post="Adding. Don't fade this.",
                               dms=[DirectMessage(to="CAUT-04", text="Read the suit."), DirectMessage(to="WHALE-01", text="hi")])
    msgs = messages_from_decision("FOMO-03", decision, "A", DAY, friends=["CAUT-04"])
    assert [(m.kind, m.recipient) for m in msgs] == [("post", None), ("dm", "CAUT-04")]
    yesterday = [PersonaMessage(simulation_date=DAY, round="B", sender="CAUT-09", kind="post", text="Holding, as ever."),
                 PersonaMessage(simulation_date=DAY, round="B", sender="PANIC-01", kind="post", text="is this it?"),
                 PersonaMessage(simulation_date=DAY, round="evening", sender="METH-05", kind="group", recipient="macro-desk", text="Fed.")]
    social = Social(follows=["FOMO-03", "CAUT-09"], friends={"FOMO-03": "brother"}, groups=["macro-desk"])
    feed = build_feed("CAUT-04", social, msgs, yesterday)
    assert [(f["from"], f["kind"], f["when"]) for f in feed] == [
        ("FOMO-03", "post", "today, round A"), ("FOMO-03", "dm", "today, round A"),
        ("CAUT-09", "post", "yesterday"), ("METH-05", "group", "yesterday, macro-desk"),
    ]
    assert build_feed("PANIC-03", Social(), msgs, yesterday) is None, "nothing addressed to me is null, not empty"
    assert build_feed("FOMO-03", social, msgs, []) is None, "my own words are not my feed"
    assert group_members({"A": Social(groups=["g1"]), "B": Social(groups=["g1", "g2"]), "C": None}) == {"g1": ["A", "B"], "g2": ["B"]}
    assert top_posts(msgs + yesterday, n=2) == [{"code": "FOMO-03", "round": "A", "text": "Adding. Don't fade this."},
                                                {"code": "CAUT-09", "round": "B", "text": "Holding, as ever."}]
