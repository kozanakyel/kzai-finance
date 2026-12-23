"""What a person expects next, and whether it came true. Pure.

Since 2026-11-22 the close asks a person what they expect for tomorrow and for the week, and
what they do with their money tonight because of it (owner: "bu kişilerin aklında hep yarın
olmalı"). The answer's ``outlook`` is stored on the decision; ``read`` (bullish / bearish /
unclear), which the belief balance, the API and the site read, is derived from the tomorrow
answer, so everything that counted reads now counts expectations.

Since 2026-12-23 tomorrow may also be answered ``NO_VIEW``: one day is not a stretch this person looks
at. That is no read, and so is a tomorrow left empty, which stays None. Days stored before keep what
they say: there an empty answer was written down as "unsure".

The next close tells whether a call came true (``came_true``). A move within ``FLAT_BAND_PCT`` either way
is "flat"; "unsure" and no view are never scored. The score is for whoever studies the crowd: since
2026-12-23 the people are not shown it. Nothing here moves money.
"""
from __future__ import annotations

from collections.abc import Iterable
from typing import Optional

OUTLOOKS: tuple[str, ...] = ("up", "down", "flat", "unsure")
NO_VIEW = "not_my_horizon"             # an answer about tomorrow only
READ_OF_OUTLOOK: dict[str, str] = {"up": "bullish", "down": "bearish", "flat": "unclear", "unsure": "unclear"}
FLAT_BAND_PCT = 0.5


def clean_outlook(value: object) -> Optional[str]:
    """One of ``OUTLOOKS``, or None for anything else."""
    text = str(value or "").strip().lower()
    return text if text in OUTLOOKS else None


def clean_tomorrow(value: object) -> Optional[str]:
    """One of ``OUTLOOKS`` or ``NO_VIEW``, or None for anything else."""
    return NO_VIEW if str(value or "").strip().lower() == NO_VIEW else clean_outlook(value)


def read_from_outlook(tomorrow: Optional[str]) -> Optional[str]:
    return READ_OF_OUTLOOK.get(tomorrow) if tomorrow else None


def move_pct(then: float, now: float) -> float:
    return round((now / then - 1) * 100, 2) if then else 0.0


def came_true(said: Optional[str], move: float) -> Optional[bool]:
    """Whether "up", "down" or "flat" matched a close-to-close move; None for "unsure", no view or nothing."""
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
    said = [d for d in sorted(days, key=lambda d: d.simulation_date)
            if d.decision.outlook_tomorrow or d.decision.outlook_week]
    if not said:
        return None
    last = said[-1]
    return {
        "date": last.simulation_date.isoformat(),
        "i_said_tomorrow": last.decision.outlook_tomorrow,
        "i_said_this_week": last.decision.outlook_week,
        "because": last.decision.read_note or None,
        "would_change_my_mind": last.decision.outlook_change or None,
        "my_plan": last.decision.plan or None,
        "close_then": round(last.order.price, 2),
        "close_now": round(close_now, 2),
        "move_since_pct": move_pct(last.order.price, close_now),
    }


__all__ = [
    "FLAT_BAND_PCT", "NO_VIEW", "OUTLOOKS", "READ_OF_OUTLOOK", "came_true", "clean_outlook", "clean_tomorrow",
    "last_outlook_block", "move_pct", "read_from_outlook",
]
