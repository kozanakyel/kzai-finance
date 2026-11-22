"""What a person expects next, and whether it came true. Pure.

Since 2026-11-22 the close asks a person what they expect for tomorrow and for the week, and
what they do with their money tonight because of it (owner: "bu kişilerin aklında hep yarın
olmalı"). The answer's ``outlook`` is stored on the decision; ``read`` (bullish / bearish /
unclear), which the belief balance, the API and the site read, is derived from the tomorrow
answer, so everything that counted reads now counts expectations.

The next close tells whether the call came true. A move within ``FLAT_BAND_PCT`` either way is
"flat"; "unsure" is never scored. Nothing here moves money.
"""
from __future__ import annotations

from collections.abc import Iterable
from datetime import date
from typing import Optional

OUTLOOKS: tuple[str, ...] = ("up", "down", "flat", "unsure")
READ_OF_OUTLOOK: dict[str, str] = {"up": "bullish", "down": "bearish", "flat": "unclear", "unsure": "unclear"}
FLAT_BAND_PCT = 0.5
SCORED_LAST_N = 20


def clean_outlook(value: object) -> Optional[str]:
    """One of ``OUTLOOKS``, or None for anything else."""
    text = str(value or "").strip().lower()
    return text if text in OUTLOOKS else None


def read_from_outlook(tomorrow: Optional[str]) -> Optional[str]:
    return READ_OF_OUTLOOK.get(tomorrow) if tomorrow else None


def move_pct(then: float, now: float) -> float:
    return round((now / then - 1) * 100, 2) if then else 0.0


def came_true(said: Optional[str], move: float) -> Optional[bool]:
    """Whether "up", "down" or "flat" matched a close-to-close move; None for "unsure" or nothing."""
    if said == "up":
        return move >= FLAT_BAND_PCT
    if said == "down":
        return move <= -FLAT_BAND_PCT
    if said == "flat":
        return abs(move) < FLAT_BAND_PCT
    return None


def last_outlook_block(days: Iterable, close_now: float) -> Optional[dict]:
    """What I said at my last close that carried an outlook, and what the price did since.

    ``days`` are the person's stored day records before today (``PersonaDayRecord``)."""
    said = [d for d in sorted(days, key=lambda d: d.simulation_date) if d.decision.outlook_tomorrow]
    if not said:
        return None
    last = said[-1]
    move = move_pct(last.order.price, close_now)
    return {
        "date": last.simulation_date.isoformat(),
        "i_said_tomorrow": last.decision.outlook_tomorrow,
        "i_said_this_week": last.decision.outlook_week,
        "because": last.decision.read_note or None,
        "would_change_my_mind": last.decision.outlook_change or None,
        "my_plan": last.decision.plan or None,
        "close_then": round(last.order.price, 2),
        "close_now": round(close_now, 2),
        "move_since_pct": move,
        "came_true": came_true(last.decision.outlook_tomorrow, move),
    }


def outlook_fact(days: Iterable, today: date, last_n: int = SCORED_LAST_N) -> Optional[str]:
    """One experience line: how many of my last scored next-day calls came true.

    A call is scored against the close of my next stored day; the call of my last day has no
    next close yet and waits."""
    history = sorted((d for d in days if d.simulation_date < today), key=lambda d: d.simulation_date)
    scored: list[bool] = []
    for here, after in zip(history, history[1:]):
        hit = came_true(here.decision.outlook_tomorrow, move_pct(here.order.price, after.order.price))
        if hit is not None:
            scored.append(hit)
    scored = scored[-last_n:]
    if not scored:
        return None
    return f"Of my last {len(scored)} calls for the next day, {sum(scored)} came true."


__all__ = [
    "FLAT_BAND_PCT", "OUTLOOKS", "READ_OF_OUTLOOK", "came_true", "clean_outlook", "last_outlook_block",
    "move_pct", "outlook_fact", "read_from_outlook",
]
