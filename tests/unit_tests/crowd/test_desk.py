"""Desk pages: facts from the price history up to the day, nothing guessed."""
from __future__ import annotations

from datetime import date, timedelta

from app.crowd.desk import cycle_page, desk_for, past_falls, trend_page
from app.people.models import Persona


def _series(values: list[float], start: date = date(2020, 1, 1)) -> list[tuple[date, float]]:
    return [(start + timedelta(days=i), v) for i, v in enumerate(values)]


def test_past_falls_finds_completed_falls_over_half_only() -> None:
    # data start 100 (not a record anyone saw), record 200, fall to 80 (-60%), new record 210,
    # fall to 150 (-29%, too shallow), new record 220.
    closes = _series([100, 150, 200, 120, 80, 150, 210, 150, 220])
    falls = past_falls(closes)
    assert len(falls) == 1
    f = falls[0]
    assert (f["peak"], f["low"], f["fall_pct"]) == (200, 80, -60.0)
    assert f["days_peak_to_low"] == 2 and f["days_low_to_new_record"] == 2


def test_an_unfinished_fall_is_not_a_past_fall() -> None:
    assert past_falls(_series([100, 200, 300, 100])) == []


def test_cycle_and_trend_pages_read_only_the_history_given() -> None:
    values = [100.0 + i for i in range(500)] + [599.0 - 3 * (i + 1) for i in range(60)]
    closes = _series(values)
    cycle = cycle_page(closes)
    assert cycle["all_time_high"] == 599 and cycle["close"] == round(values[-1])
    assert cycle["below_all_time_high_pct"] < 0 and cycle["days_since_all_time_high"] == 60
    trend = trend_page(closes)
    assert len(trend["weekly_closes"]) == 8 and trend["weeks_down_of_last_8"] >= 7
    assert trend["vs_avg_50d_pct"] < 0
    assert cycle_page(closes[:100]) is None and trend_page(closes[:100]) is None


def test_desk_for_reads_the_persons_kind() -> None:
    p = Persona.model_construct(persona_code="WHALE-01", traits={"desk": "cycle"})
    assert desk_for(p, {"cycle": {"close": 1}}) == {"close": 1}
    assert desk_for(Persona.model_construct(persona_code="X", traits={}), {"cycle": {}}) is None
