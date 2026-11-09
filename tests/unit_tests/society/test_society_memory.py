"""What the society remembers: notable days, its months, and what is going around — free tier."""
from __future__ import annotations

from datetime import date, timedelta

import pytest

from app.society.memory import (
    day_event,
    event_text_from_facts,
    is_notable,
    talk_of_the_town,
)
from app.society.models import SocietyMemory
from app.society.patterns import DayStory, PatternTag

pytestmark = pytest.mark.free
DAY = date(2026, 11, 5)


def _story(**counts: int) -> DayStory:
    tags = [PatternTag(code=f"FOMO-0{i + 1}", archetype="fomo_trader", pattern=p, side="SELL", usd=1.0, price=75965.5)
            for p, n in counts.items() for i in range(n)]
    return DayStory(date=DAY, move_pct=-5.53, tags=tags, counts=dict(counts))


def test_a_day_is_remembered_when_a_pattern_is_plain_to_see():
    assert is_notable(_story(stopped_out=3)) and is_notable(_story(round_trip=2))
    assert not is_notable(_story(chased_green=2, round_trip=1))


def test_the_analysts_line_is_kept_and_the_facts_stand_in_when_there_is_none():
    story = _story(round_trip=2, stopped_out=1)
    told = day_event(story, "Two who bought the green candle sold it lower the next morning.")
    assert told.kind == "event" and told.text.startswith("Two who bought") and told.facts["counts"]["round_trip"] == 2
    plain = day_event(story, "")
    assert plain.text == event_text_from_facts(story) and "2 people bought the day before and sold lower today" in plain.text
    assert day_event(_story(chased_green=1), "anything") is None


def test_what_is_going_around_is_the_last_thirty_days_and_every_month_before():
    events = [SocietyMemory(kind="event", period_start=DAY - timedelta(days=n), period_end=DAY - timedelta(days=n),
                            text=f"day {n}") for n in (40, 29, 1, 0)]
    months = [SocietyMemory(kind="month", period_start=date(2026, 9, 1), period_end=date(2026, 9, 30), text="september")]
    town = talk_of_the_town(events + months, DAY)
    assert [x.split(": ", 1)[1] for x in town["recent_days"]] == ["day 29", "day 1"], "today is not yet talk"
    assert town["earlier_months"] == ["September 2026: september"]
    assert talk_of_the_town([], DAY) is None
