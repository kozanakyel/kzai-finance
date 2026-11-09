"""The day story: patterns read from stored rows — free tier, pure."""
from __future__ import annotations

from datetime import date, timedelta
from uuid import uuid4

import pytest

from app.finance.models import Order, OrderSide, WalletState
from app.people.models import PersonaDayRecord, PersonaDecision
from app.society.patterns import (
    CANDLE_PCT,
    close_move_pct,
    day_story,
    story_facts,
    tally,
)

pytestmark = pytest.mark.free
DAY = date(2026, 11, 5)
YESTERDAY = DAY - timedelta(days=1)


def _row(code: str, side: str, price: float, day: date = DAY, *, source: str = "decision", trigger: str = "judgement",
         rnd: str | None = "B", usd: float = 1000.0, asleep: bool = False, arch: str = "fomo_trader") -> PersonaDayRecord:
    st = WalletState(cash_usd=10_000, units=0.1, equity_usd=10_000)
    s = OrderSide(side)
    signed = usd if s == OrderSide.BUY else (-usd if s == OrderSide.SELL else 0.0)
    return PersonaDayRecord(
        run_id=uuid4(), population_id="p", persona_code=code, symbol="BTCUSDT", simulation_date=day,
        archetype=arch, model="m", state_before=st, state_after=st, round=rnd,
        decision=PersonaDecision(action=s, trigger=trigger, order_source=source, asleep=asleep),
        order=Order(side=s, usd=signed, price=price),
    )


def test_bought_yesterday_and_sold_lower_today_is_a_round_trip_with_both_prices():
    yesterday = [_row("FOMO-01", "BUY", 80_207, YESTERDAY), _row("SPEC-03", "BUY", 80_207, YESTERDAY)]
    today = [_row("FOMO-01", "SELL", 75_988),
             _row("SPEC-03", "SELL", 75_988, source="reflex", trigger="stop_loss", rnd=None)]
    s = day_story(today, -5.26, yesterday)
    trips = {t.code: t for t in s.of("round_trip")}
    assert set(trips) == {"FOMO-01", "SPEC-03"}
    assert trips["FOMO-01"].bought_price == 80_207 and trips["FOMO-01"].price == 75_988
    assert trips["FOMO-01"].loss_pct == pytest.approx(-5.26, abs=0.01)
    assert trips["SPEC-03"].by == "stop_loss" and trips["FOMO-01"].by == "judgement"
    assert [t.code for t in s.of("stopped_out")] == ["SPEC-03"]
    assert s.previous_date == YESTERDAY


def test_selling_above_yesterdays_buy_or_across_a_gap_is_no_round_trip():
    higher = day_story([_row("FOMO-01", "SELL", 81_000)], 1.0, [_row("FOMO-01", "BUY", 80_000, YESTERDAY)])
    assert higher.counts["round_trip"] == 0
    gap = day_story([_row("FOMO-01", "SELL", 70_000)], -3.0, [_row("FOMO-01", "BUY", 80_000, DAY - timedelta(days=3))])
    assert gap.counts["round_trip"] == 0 and gap.previous_date is None


def test_chasing_and_dumping_count_only_judgement_on_a_big_candle():
    green = [_row("FOMO-01", "BUY", 1.0), _row("WHALE-03", "BUY", 1.0, source="schedule", trigger="dca", rnd=None),
             _row("CAUT-01", "BUY", 1.0, asleep=True, source="asleep")]
    assert [t.code for t in day_story(green, CANDLE_PCT, []).of("chased_green")] == ["FOMO-01"]
    assert day_story(green, CANDLE_PCT - 0.01, []).counts["chased_green"] == 0, "below the candle threshold"
    red = [_row("PANIC-01", "SELL", 1.0)]
    assert [t.code for t in day_story(red, -3.0, []).of("dumped_red")] == ["PANIC-01"]
    assert day_story(red, None, []).counts["dumped_red"] == 0, "no move measured, no candle"


def test_round_b_on_the_same_side_as_a_followed_round_a_leader_is_copying():
    rows = [_row("FOMO-03", "BUY", 1.0, rnd="A"), _row("FOMO-01", "BUY", 1.0), _row("FOMO-02", "SELL", 1.0),
            _row("METH-01", "BUY", 1.0)]
    follows = {"FOMO-01": ["FOMO-03"], "FOMO-02": ["FOMO-03"]}
    s = day_story(rows, 0.5, [], follows)
    assert [(t.code, t.leader) for t in s.of("followed_leader")] == [("FOMO-01", "FOMO-03")]
    assert s.copied == {"FOMO-03": ["FOMO-01"]}, "the opposite side and a non-follower do not count"
    assert day_story(rows, 0.5, []).counts["followed_leader"] == 0, "without the follow map nobody copied"


def test_facts_for_the_note_and_the_tally_over_days():
    yesterday = [_row("FOMO-01", "BUY", 100.0, YESTERDAY)]
    s = day_story([_row("FOMO-01", "SELL", 90.0)], -10.0, yesterday)
    facts = story_facts(s)
    assert facts["round_trips"] == [{"code": "FOMO-01", "archetype": "fomo_trader", "bought_yesterday_at": 100.0,
                                      "sold_today_at": 90.0, "change_pct": -10.0, "sold_by": "judgement",
                                      "sold_usd": 1000.0}]
    assert facts["people"]["dumped_red"] == ["FOMO-01"]
    assert facts["round_trips_by"] == {"judgement": 1}
    t = tally([s, day_story([_row("FOMO-02", "HOLD", 90.0)], 0.0, [])])
    assert t["days"] == 2 and t["events"]["round_trip"] == 1 and t["days_with"]["dumped_red"] == 1
    assert close_move_pct(105.0, 100.0) == 5.0 and close_move_pct(105.0, None) is None


def test_an_empty_day_tells_nothing():
    s = day_story([], 1.0, [])
    assert s.tags == [] and s.counts == {}
