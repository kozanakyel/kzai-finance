"""The patterns a crowd falls into, read from stored rows. Pure: no model, no database.

A pattern is a fact about one person on one day, checked against the ledger:

* ``chased_green``    bought by their own judgement on a day the close rose at least ``CANDLE_PCT``.
* ``dumped_red``      sold by their own judgement on a day the close fell at least ``CANDLE_PCT``.
* ``round_trip``      bought on the day before and sold today at a lower price.
* ``stopped_out``     a stop-loss sold for them today, with no model call.
* ``followed_leader`` acted in Round B on the same side as someone they follow who acted in Round A.

A day story groups them so a note or a page can tell the day as it happened: who bought the
green candle yesterday, who of them sold today and at what price, who copied whom. Patterns are
descriptions, not grades: the crowd is meant to be wrong, and these say how.
"""
from __future__ import annotations

from collections.abc import Iterable, Mapping
from datetime import date, timedelta

from pydantic import BaseModel, Field

from app.people.models import PersonaDayRecord

CANDLE_PCT = 2.0
STOP_TRIGGER = "stop_loss"
PATTERNS: tuple[str, ...] = ("chased_green", "dumped_red", "round_trip", "stopped_out", "followed_leader")


class PatternTag(BaseModel):
    """One person, one pattern, one day."""

    code: str
    archetype: str
    pattern: str
    side: str
    usd: float
    price: float
    leader: str | None = None            # followed_leader: whom they copied
    bought_price: float | None = None    # round_trip: yesterday's fill
    bought_usd: float | None = None      # round_trip: what yesterday's buy cost
    loss_pct: float | None = None        # round_trip: today's price against yesterday's fill
    by: str | None = None                # round_trip: "stop_loss", "judgement", ...


class DayStory(BaseModel):
    """Every pattern of one day, with the counts a reader needs first."""

    date: date
    move_pct: float | None = None        # the day's close-to-close change, as stored
    previous_date: date | None = None    # the day round trips are measured from, if it was the day before
    candle_pct: float = CANDLE_PCT
    tags: list[PatternTag] = Field(default_factory=list)
    counts: dict[str, int] = Field(default_factory=dict)
    copied: dict[str, list[str]] = Field(default_factory=dict)   # leader -> who copied them today

    def of(self, pattern: str) -> list[PatternTag]:
        return [t for t in self.tags if t.pattern == pattern]


def _side(d: PersonaDayRecord) -> str:
    return d.order.side.value


def _by_judgement(d: PersonaDayRecord) -> bool:
    return d.decision.order_source == "decision" and not d.decision.asleep and not d.decision.is_fallback


def _tag(d: PersonaDayRecord, pattern: str, **extra) -> PatternTag:
    return PatternTag(
        code=d.persona_code, archetype=d.archetype, pattern=pattern, side=_side(d),
        usd=round(abs(d.order.usd), 2), price=round(d.order.price, 2), **extra,
    )


def day_story(
    today: Iterable[PersonaDayRecord],
    move_pct: float | None,
    yesterday: Iterable[PersonaDayRecord] = (),
    follows: Mapping[str, Iterable[str]] | None = None,
    candle_pct: float = CANDLE_PCT,
) -> DayStory:
    """The patterns of one stored day.

    ``yesterday`` counts only when it is the calendar day before: a round trip across a gap
    in the record would be a different story. ``follows`` maps a person to the codes they
    follow; without it nobody is said to have followed anyone.
    """
    rows = sorted(today, key=lambda d: d.persona_code)
    if not rows:
        return DayStory(date=date.min, move_pct=move_pct, candle_pct=candle_pct)
    day = rows[0].simulation_date
    before = {d.persona_code: d for d in yesterday if d.simulation_date == day - timedelta(days=1)}
    follows = {k: set(v) for k, v in (follows or {}).items()}
    tags: list[PatternTag] = []

    for d in rows:
        side = _side(d)
        if side == "HOLD":
            continue
        if _by_judgement(d) and move_pct is not None:
            if side == "BUY" and move_pct >= candle_pct:
                tags.append(_tag(d, "chased_green"))
            if side == "SELL" and move_pct <= -candle_pct:
                tags.append(_tag(d, "dumped_red"))
        if side == "SELL" and d.decision.trigger == STOP_TRIGGER:
            tags.append(_tag(d, "stopped_out"))
        prev = before.get(d.persona_code)
        if side == "SELL" and prev is not None and _side(prev) == "BUY" and d.order.price < prev.order.price:
            tags.append(_tag(
                d, "round_trip", bought_price=round(prev.order.price, 2), bought_usd=round(abs(prev.order.usd), 2),
                loss_pct=round((d.order.price / prev.order.price - 1) * 100, 2), by=d.decision.trigger,
            ))

    leaders = {d.persona_code: _side(d) for d in rows if d.round == "A" and _by_judgement(d) and _side(d) != "HOLD"}
    copied: dict[str, list[str]] = {}
    for d in rows:
        if d.round != "B" or not _by_judgement(d) or _side(d) == "HOLD":
            continue
        for leader in sorted(follows.get(d.persona_code, ())):
            if leaders.get(leader) == _side(d):
                tags.append(_tag(d, "followed_leader", leader=leader))
                copied.setdefault(leader, []).append(d.persona_code)
                break

    counts = {p: sum(1 for t in tags if t.pattern == p) for p in PATTERNS}
    return DayStory(
        date=day, move_pct=move_pct, previous_date=(day - timedelta(days=1)) if before else None,
        candle_pct=candle_pct, tags=tags, counts=counts, copied=copied,
    )


def story_facts(story: DayStory) -> dict:
    """The day story as the analyst note reads it: codes, prices and counts, nothing inferred."""
    named = {p: [t.code for t in story.of(p)] for p in PATTERNS if story.of(p)}
    return {
        "move_pct": story.move_pct,
        "candle_pct": story.candle_pct,
        "counts": story.counts,
        "people": named,
        "round_trips": [
            {"code": t.code, "archetype": t.archetype, "bought_yesterday_at": t.bought_price,
             "sold_today_at": t.price, "change_pct": t.loss_pct, "sold_by": t.by, "sold_usd": t.usd}
            for t in story.of("round_trip")
        ],
        # Counted here so the note never has to count: how the round trips were sold.
        "round_trips_by": {
            by: sum(1 for t in story.of("round_trip") if t.by == by)
            for by in sorted({t.by or "unknown" for t in story.of("round_trip")})
        },
        "copied": story.copied,
    }


def tally(stories: Iterable[DayStory]) -> dict:
    """How often each pattern happened over a run of days, and on how many days."""
    stories = list(stories)
    return {
        "days": len(stories),
        "events": {p: sum(s.counts.get(p, 0) for s in stories) for p in PATTERNS},
        "days_with": {p: sum(1 for s in stories if s.counts.get(p, 0)) for p in PATTERNS},
    }


def close_move_pct(close: float, previous_close: float | None) -> float | None:
    """Close-to-close change in percent, or None without a previous close."""
    if not previous_close:
        return None
    return round((close / previous_close - 1) * 100, 2)


__all__ = ["CANDLE_PCT", "PATTERNS", "DayStory", "PatternTag", "close_move_pct", "day_story", "story_facts", "tally"]
