"""What the society remembers: the days the crowd will talk about, and its months. Pure.

A day is an event when a pattern of the day story is plain to see: at least ``NOTABLE_PEOPLE``
people fell into the same pattern, or at least ``NOTABLE_ROUND_TRIPS`` bought yesterday and sold
lower today. The analyst writes how people would retell it; when there is no note, the facts are
written out plainly. On the last day of a month the month is summed up. Every person reads what
is going around: the events of the last ``RECENT_DAYS`` days, dated, and every month before
(owner's design, 2026-11-08). Nothing is deleted.
"""
from __future__ import annotations

from collections.abc import Iterable
from datetime import date, timedelta

from app.society.models import SocietyMemory
from app.society.patterns import PATTERNS, DayStory

NOTABLE_PEOPLE = 3
NOTABLE_ROUND_TRIPS = 2
RECENT_DAYS = 30

_WORDS = {
    "chased_green": "bought the green candle",
    "dumped_red": "sold into the red candle",
    "round_trip": "bought the day before and sold lower today",
    "stopped_out": "were sold out by their stops",
    "followed_leader": "copied someone they follow",
}


def is_notable(story: DayStory) -> bool:
    counts = story.counts or {}
    return (any(counts.get(p, 0) >= NOTABLE_PEOPLE for p in PATTERNS)
            or counts.get("round_trip", 0) >= NOTABLE_ROUND_TRIPS)


def event_facts(story: DayStory) -> dict:
    return {"move_pct": story.move_pct, "counts": story.counts,
            "people": {p: [t.code for t in story.of(p)] for p in PATTERNS if story.of(p)}}


def event_text_from_facts(story: DayStory) -> str:
    """The plain sentence when no analyst note was written: who did what, from the ledger."""
    move = f"the close moved {story.move_pct:+.2f}%" if story.move_pct is not None else "the close moved"
    parts = [f"{len(story.of(p))} people {_WORDS[p]} ({', '.join(t.code for t in story.of(p))})"
             for p in PATTERNS if story.of(p)]
    return f"{story.date.isoformat()}: {move}; " + "; ".join(parts) + "."


def day_event(story: DayStory, analyst_line: str | None) -> SocietyMemory | None:
    """The day as the society will remember it, or None on an unremarkable day."""
    if not is_notable(story):
        return None
    text = (analyst_line or "").strip() or event_text_from_facts(story)
    return SocietyMemory(kind="event", period_start=story.date, period_end=story.date, text=text,
                         facts=event_facts(story))


def is_month_end(day: date) -> bool:
    return (day + timedelta(days=1)).month != day.month


def talk_of_the_town(memories: Iterable[SocietyMemory], today: date, recent_days: int = RECENT_DAYS) -> dict | None:
    """What is going around: the last ``recent_days`` days' events, dated, and every month before,
    oldest first. None when the society remembers nothing yet."""
    since = today - timedelta(days=recent_days)
    mine = sorted(memories, key=lambda m: (m.period_end, m.created_at))
    recent = [f"{m.period_end.isoformat()}: {m.text}" for m in mine
              if m.kind == "event" and since <= m.period_end < today]
    months = [f"{m.period_start.strftime('%B %Y')}: {m.text}" for m in mine
              if m.kind == "month" and m.period_end < today]
    if not recent and not months:
        return None
    return {"recent_days": recent or None, "earlier_months": months or None}


__all__ = [
    "NOTABLE_PEOPLE",
    "NOTABLE_ROUND_TRIPS",
    "RECENT_DAYS",
    "day_event",
    "event_facts",
    "event_text_from_facts",
    "is_month_end",
    "is_notable",
    "talk_of_the_town",
]
