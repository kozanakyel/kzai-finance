"""Wake-ups between two closes. Pure: no model, no database.

Twice a day (``WAKE_TIMES_UTC``) every person with a written life may pick up their phone. Where
they are in their own day decides how likely that is: their ``life.yaml`` day plan, in their own
time zone, says what they are doing at that hour and whether they check the market then. A
decision model (Jev) reads that moment and gives probabilities for whether they look, how they
feel and what they do first; ``draw`` picks from those probabilities with a seed per person, day
and slot, so a replayed day wakes the same people the same way. Words only: no money moves
between closes in this phase (owner, 2026-11-08).
"""
from __future__ import annotations

import random
from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

from app.people.life import DaySlot, LifeFacts
from app.society.models import PersonaMessage, PersonaWake

WAKE_TIMES_UTC: tuple[time, ...] = (time(8, 0), time(16, 0))
LOOK = ("looks", "does_not_look")
MOODS = ("calm", "restless", "anxious", "hopeful", "low", "excited")
ACTIONS = ("check_price", "read_news", "search", "post", "message_friend", "change_follow", "nothing")
WORD_ACTIONS = ("post", "message_friend", "change_follow")


def slot_label(at: time) -> str:
    return f"wake-{at.strftime('%H%M')}"


def wake_moment(day: date, at: time) -> datetime:
    return datetime.combine(day, at, tzinfo=timezone.utc)


def _minutes(hhmm: str) -> int:
    h, m = hhmm.split(":")
    return int(h) * 60 + int(m)


def local_slot(life: LifeFacts, moment: datetime) -> tuple[str, DaySlot | None]:
    """``(local time "HH:MM", the day-plan slot they are in or None)`` at a UTC moment."""
    local = moment.astimezone(ZoneInfo(life.timezone))
    now = local.hour * 60 + local.minute
    for slot in life.day_plan:
        start, end = _minutes(slot.start), _minutes(slot.end)
        inside = start <= now < end if start <= end else (now >= start or now < end)   # a slot past midnight
        if inside:
            return local.strftime("%H:%M"), slot
    return local.strftime("%H:%M"), None


def unexplained_move(move_pct: float | None, line_pct: float | None) -> str | None:
    """The move since yesterday's close in plain words, when it is past this person's own
    line (``attention.move_pct``); None otherwise. The only paper they hold was printed at
    yesterday's close, so nothing they have read can explain a move made after it. A fact
    for the person to wonder about, never an instruction."""
    if move_pct is None or line_pct is None or abs(move_pct) < line_pct:
        return None
    return (f"The price is {'down' if move_pct < 0 else 'up'} {abs(move_pct):.2f}% since yesterday's close. "
            "The paper you have was printed before that.")


def wake_state(
    who: str,
    local_time: str,
    slot: DaySlot | None,
    market: dict,
    yesterday: dict | None,
    feed: list[dict] | None,
    surprised: bool = False,
) -> str:
    """The moment as plain text for the decision model: who, where in their day, what they
    did yesterday, what the price did since, what is in their feed."""
    lines = [who, f"It is {local_time} where they live."]
    if slot is None:
        lines.append("Their day plan has nothing at this hour.")
    else:
        lines.append(f"Right now: {slot.what}" + (" (a time they usually check the market)." if slot.checks_market
                                                  else " (not a time they usually check the market)."))
    if yesterday:
        lines.append(f"At yesterday's close they did {yesterday.get('action')} and wrote: {yesterday.get('journal') or '(nothing)'}")
        if yesterday.get("unrealized_pnl_pct") is not None:
            lines.append(f"Their position stands at {yesterday['unrealized_pnl_pct']}% unrealized.")
    if market.get("move_since_close_pct") is not None:
        lines.append(f"Since yesterday's close the price moved {market['move_since_close_pct']:+.2f}% "
                     f"(now {market.get('price')}).")
        if surprised:
            lines.append("That is a bigger move than this person usually lets pass, and nothing they have read "
                         "was written after it.")
    if feed:
        lines.append("In their feed: " + " | ".join(f"{i.get('from')}: {i.get('text')}" for i in feed))
    return "\n".join(lines)


def draw(probabilities: dict[str, float], options: tuple[str, ...], key: str) -> str:
    """One option, drawn from the probabilities with a fixed seed (missing options weigh zero)."""
    weights = [max(0.0, float(probabilities.get(o, 0.0) or 0.0)) for o in options]
    if sum(weights) <= 0:
        return options[-1]
    return random.Random(key).choices(options, weights=weights, k=1)[0]


def seed_key(namespace: str, code: str, day: date, label: str, what: str) -> str:
    return f"{namespace}:{code}:{day.isoformat()}:{label}:{what}"


def since_close(prices: list[tuple[datetime, float]], moment: datetime, close: float | None) -> dict:
    """The price at the last hour before ``moment`` and its move from yesterday's close."""
    seen = [(t, p) for t, p in prices if t <= moment]
    if not seen:
        return {"price": close, "move_since_close_pct": None}
    price = seen[-1][1]
    move = round((price / close - 1) * 100, 2) if close else None
    return {"price": round(price, 2), "move_since_close_pct": move, "as_of": seen[-1][0].isoformat()}


def wake_messages(wakes: list[PersonaWake]) -> list[PersonaMessage]:
    """Posts and messages written at wake-ups, as feed items for whoever reads them later."""
    out: list[PersonaMessage] = []
    for w in wakes:
        if w.post:
            out.append(PersonaMessage(simulation_date=w.simulation_date, round=w.slot, sender=w.persona_code,
                                      kind="post", text=w.post))
        for dm in w.dms:
            out.append(PersonaMessage(simulation_date=w.simulation_date, round=w.slot, sender=w.persona_code,
                                      kind="dm", recipient=str(dm.get("to")), text=str(dm.get("text"))))
    return out


def day_so_far(wakes: list[PersonaWake], code: str) -> list[dict] | None:
    """My own wake-ups today, for the close: when, where I was, how I felt, what I did, what I wrote."""
    mine = [{"time": w.local_time, "doing": w.doing, "mood": w.mood, "did": w.action, "note": w.note,
             "expected": w.expected}
            for w in sorted(wakes, key=lambda w: w.slot) if w.persona_code == code and w.looked]
    return mine or None


def day_window(day: date) -> tuple[datetime, datetime]:
    start = datetime.combine(day, time(0, 0), tzinfo=timezone.utc)
    return start, start + timedelta(days=1)


__all__ = [
    "ACTIONS",
    "LOOK",
    "MOODS",
    "WAKE_TIMES_UTC",
    "WORD_ACTIONS",
    "day_so_far",
    "day_window",
    "draw",
    "local_slot",
    "seed_key",
    "since_close",
    "slot_label",
    "unexplained_move",
    "wake_moment",
    "wake_messages",
    "wake_state",
]
