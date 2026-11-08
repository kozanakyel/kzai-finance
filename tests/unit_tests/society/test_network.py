"""Who reads whom, and how a person changes it — free tier, no model calls."""
from __future__ import annotations

import json
from datetime import date, timedelta

import pytest

from app.finance.models import Order, OrderSide, WalletState
from app.people.models import FollowChange, PersonaDayRecord, PersonaDecision
from app.people.validator import validate_decision
from app.society.models import PersonaMessage, PersonaRelation
from app.society.network import (
    COOLDOWN_DAYS,
    MAX_FOLLOWS,
    accept_changes,
    current_follows,
    seen_around,
    track,
    visible_codes,
)

pytestmark = pytest.mark.free

DAY = date(2026, 10, 7)


def _rel(code: str, other: str, kind: str, day: date) -> PersonaRelation:
    return PersonaRelation(simulation_date=day, persona_code=code, other_code=other, kind=kind, reason="r")


def test_todays_follows_are_the_seed_with_earlier_changes_applied():
    seed = {"FOMO-01": ["FOMO-03"], "FOMO-02": ["FOMO-03"]}
    events = [_rel("FOMO-01", "FOMO-03", "unfollow", DAY - timedelta(days=2)),
              _rel("FOMO-01", "METH-07", "follow", DAY - timedelta(days=2)),
              _rel("FOMO-02", "SPEC-01", "follow", DAY)]          # today's change counts from tomorrow
    now = current_follows(seed, events, before=DAY)
    assert now == {"FOMO-01": ["METH-07"], "FOMO-02": ["FOMO-03"]}
    assert current_follows(seed, events)["FOMO-02"] == ["FOMO-03", "SPEC-01"]


def test_a_change_stands_only_inside_the_rules():
    pop = {"FOMO-01", "FOMO-03", "METH-07", "SPEC-01", "WHALE-02"}
    go = FollowChange(code="METH-07", why="his system was out before the drop")
    stop = FollowChange(code="FOMO-03", why="his last calls lost me money")
    rows, notes = accept_changes("FOMO-01", go, stop, ["FOMO-03"], {"METH-07"}, pop, [], DAY)
    assert [(r.kind, r.other_code) for r in rows] == [("unfollow", "FOMO-03"), ("follow", "METH-07")] and not notes

    refused = {
        "unseen": accept_changes("FOMO-01", FollowChange(code="WHALE-02", why="x"), None, [], {"METH-07"}, pop, [], DAY),
        "self": accept_changes("FOMO-01", FollowChange(code="FOMO-01", why="x"), None, [], {"FOMO-01"}, pop, [], DAY),
        "no reason": accept_changes("FOMO-01", FollowChange(code="METH-07", why=" "), None, [], {"METH-07"}, pop, [], DAY),
        "not followed": accept_changes("FOMO-01", None, FollowChange(code="SPEC-01", why="x"), [], set(), pop, [], DAY),
        "cooldown": accept_changes("FOMO-01", FollowChange(code="FOMO-03", why="back"), None, [], {"FOMO-03"}, pop,
                                   [_rel("FOMO-01", "FOMO-03", "unfollow", DAY - timedelta(days=COOLDOWN_DAYS - 1))], DAY),
        "full": accept_changes("FOMO-01", go, None, [f"X-{i}" for i in range(MAX_FOLLOWS)], {"METH-07"}, pop, [], DAY),
        "offline": accept_changes("FOMO-01", go, None, [], {"METH-07"}, pop, [], DAY, role="offline"),
    }
    for name, (rows, notes) in refused.items():
        assert rows == [] and notes, name
    later = accept_changes("FOMO-01", FollowChange(code="FOMO-03", why="back"), None, [], {"FOMO-03"}, pop,
                           [_rel("FOMO-01", "FOMO-03", "unfollow", DAY - timedelta(days=COOLDOWN_DAYS))], DAY)
    assert len(later[0]) == 1


def test_going_around_comes_from_people_you_know_then_broadcasters():
    follows = {"FOMO-01": ["FOMO-03"], "SPEC-03": ["METH-07"], "FOMO-03": []}
    posts = [PersonaMessage(simulation_date=DAY, round="A", sender=s, kind="post", text=f"{s} says")
             for s in ("FOMO-03", "METH-07", "WHALE-02", "SPEC-04")]
    roles = {"WHALE-02": "broadcaster"}
    seen = seen_around("FOMO-01", follows, {"FOMO-01": ["SPEC-03"]}, {}, roles, posts)
    assert [s["from"] for s in seen] == ["METH-07", "WHALE-02"]          # never someone already followed
    assert seen[0]["why_you_see_it"] == "people you know read them"
    assert seen_around("FOMO-01", follows, {}, {}, {"FOMO-01": "offline"}, posts) is None
    assert visible_codes({"feed": [{"from": "FOMO-03"}], "seen_around": seen, "me": {"friends": {"SPEC-03": "x"}}}) == {
        "FOMO-03", "METH-07", "WHALE-02", "SPEC-03"}


def test_a_track_counts_every_buy_and_sell_at_todays_close():
    def day(n: int, side: OrderSide, price: float) -> PersonaDayRecord:
        state = WalletState(cash_usd=1.0, units=0.0, equity_usd=1.0)
        return PersonaDayRecord(run_id=__import__("uuid").uuid4(), population_id="p", persona_code="FOMO-03", symbol="BTCUSDT",
                                simulation_date=DAY - timedelta(days=n), archetype="fomo_trader", model="m",
                                state_before=state, decision=PersonaDecision(trigger="t", action=side, size_pct=1),
                                order=Order(side=side, price=price), state_after=state)
    days = [day(1, OrderSide.BUY, 100.0), day(3, OrderSide.BUY, 120.0), day(5, OrderSide.SELL, 90.0), day(30, OrderSide.BUY, 1.0)]
    assert track(days, 110.0, DAY) == "so far: 3 buy(s), 2 now above the price paid; 1 sell(s), 0 now below the price sold"
    assert track(days, 110.0, DAY, window=14).startswith("last 14 days: 2 buy(s)")
    assert track([], 110.0, DAY) == "no buys or sells yet"


def test_the_answer_carries_follow_and_unfollow_as_words():
    payload = {"me": {"code": "FOMO-01", "friends": {}}, "market": {"close": 1.0}}
    raw = ('{"evidence": [{"source": "market.close", "value": 1.0}], "read": "unclear", "read_note": "x", '
           '"action": "HOLD", "conviction": "light", "journal": "x", '
           '"follow": {"code": "METH-07", "why": "out before the drop"}, "unfollow": {"code": "", "why": ""}}')
    d = validate_decision(json.loads(raw), payload, sizes=None).decision
    assert d.follow == FollowChange(code="METH-07", why="out before the drop") and d.unfollow is None
