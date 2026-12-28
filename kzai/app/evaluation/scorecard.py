"""The crowd's scorecard as a reader asks it. Pure, free.

The question a reader asks of a call is plain: when the crowd picked a side,
did the next close go that way? So the headline here is the directional hit
count by sign alone, no band:

* a ``bullish`` day is right when the next close is above the day's close,
* a ``bearish`` day is right when it is below,
* a ``neutral`` day is not a call and is not counted in the hit rate.

Beside it, and smaller on every page:

* whether each call simply repeated the colour of the day it was made on
  (``followed_the_day``) or went against it, and how often it was right then,
* how often a ``neutral`` day really stayed flat (inside the shared ±1% band,
  the one place the band is still used, and named as such),
* the money: the crowd's P&L against holding, taken from the scored record.

``own_verdict`` on a day is a note beside the call: what the people's own decisions
would read without the automatic orders. The call that is scored never changes.

``days`` lists every scored day so a page can draw the strip without asking
for each stored day. Nothing here writes, and every rate carries its n.
"""
from __future__ import annotations

from datetime import date, timedelta

from pydantic import BaseModel, Field

from app.crowd.models import CrowdRunRecord
from app.evaluation.crowd_record import CrowdTrackRecord, latest_run_per_day
from app.evaluation.track_record import DIRECTION_THRESHOLD_PCT
from app.market.models import DailyPrice


class ScoredDay(BaseModel):
    date: date
    verdict: str                          # bullish | bearish | neutral
    mode: str                             # live | replay
    day_move_pct: float | None            # the day the crowd lived: close vs the close before
    next_move_pct: float                  # what it was scored on: the next close vs this one
    hit: bool | None                      # None on a neutral day: not a call
    own_verdict: str | None = None        # the day's own decisions alone; None when not known


class SideCount(BaseModel):
    n: int = 0
    hits: int = 0


class Directional(BaseModel):
    n: int = 0                            # days the crowd picked a side
    hits: int = 0                         # next close went that way (by sign)
    bullish: SideCount = Field(default_factory=SideCount)
    bearish: SideCount = Field(default_factory=SideCount)
    followed_the_day: int = 0             # the call repeated the colour of its own day
    against_the_day: int = 0              # the call went the other way
    against_the_day_hits: int = 0
    avg_move_when_right_pct: float | None = None
    avg_move_when_wrong_pct: float | None = None


class Neutral(BaseModel):
    n: int = 0
    flat: int = 0                         # the next close stayed inside ±band_pct
    band_pct: float = DIRECTION_THRESHOLD_PCT


class Money(BaseModel):
    crowd_pnl_pct: float | None = None    # net of deposits
    hold_pct: float | None = None
    mm_pnl_usd: float | None = None


class CrowdScorecard(BaseModel):
    population_id: str
    symbol: str
    first_day: date | None = None
    last_day: date | None = None          # newest scored day (it has a next close)
    days_scored: int = 0
    mode_counts: dict[str, int] = Field(default_factory=dict)
    calls: dict[str, int] = Field(default_factory=dict)
    directional: Directional = Field(default_factory=Directional)
    neutral: Neutral = Field(default_factory=Neutral)
    money: Money = Field(default_factory=Money)
    days: list[ScoredDay] = Field(default_factory=list)


def _pct(a: float, b: float) -> float:
    return (b - a) / a * 100


def score_crowd(
    runs: list[CrowdRunRecord],
    prices: list[DailyPrice],
    record: CrowdTrackRecord | None = None,
    band_pct: float = DIRECTION_THRESHOLD_PCT,
) -> CrowdScorecard:
    """One population's scorecard. Only days whose next close exists are scored;
    the newest run waits for tomorrow's close, as everywhere else."""
    if not runs:
        return CrowdScorecard(population_id="", symbol="")
    close_by_date = {p.date: p.close for p in prices}
    card = CrowdScorecard(population_id=runs[0].population_id, symbol=runs[0].symbol)
    card.neutral.band_pct = band_pct
    right_moves: list[float] = []
    wrong_moves: list[float] = []
    for r in latest_run_per_day(runs):
        nxt = close_by_date.get(r.simulation_date + timedelta(days=1))
        if nxt is None or not r.close:
            continue
        prev = close_by_date.get(r.simulation_date - timedelta(days=1))
        day_move = _pct(prev, r.close) if prev else None
        next_move = _pct(r.close, nxt)
        verdict = r.verdict if r.verdict in ("bullish", "bearish") else "neutral"
        hit: bool | None = None
        if verdict == "neutral":
            card.neutral.n += 1
            card.neutral.flat += abs(next_move) <= band_pct
        else:
            up = verdict == "bullish"
            hit = next_move > 0 if up else next_move < 0
            side = card.directional.bullish if up else card.directional.bearish
            side.n += 1
            side.hits += hit
            card.directional.n += 1
            card.directional.hits += hit
            (right_moves if hit else wrong_moves).append(abs(next_move))
            if day_move is not None and day_move != 0:
                if (day_move > 0) == up:
                    card.directional.followed_the_day += 1
                else:
                    card.directional.against_the_day += 1
                    card.directional.against_the_day_hits += hit
        card.calls[verdict] = card.calls.get(verdict, 0) + 1
        card.mode_counts[r.mode] = card.mode_counts.get(r.mode, 0) + 1
        card.days.append(ScoredDay(date=r.simulation_date, verdict=verdict, mode=r.mode,
                                   day_move_pct=round(day_move, 3) if day_move is not None else None,
                                   next_move_pct=round(next_move, 3), hit=hit,
                                   own_verdict=record.own_verdicts.get(r.simulation_date) if record else None))
    card.days_scored = len(card.days)
    if card.days:
        card.first_day, card.last_day = card.days[0].date, card.days[-1].date
    if right_moves:
        card.directional.avg_move_when_right_pct = round(sum(right_moves) / len(right_moves), 2)
    if wrong_moves:
        card.directional.avg_move_when_wrong_pct = round(sum(wrong_moves) / len(wrong_moves), 2)
    if record is not None:
        card.money = Money(crowd_pnl_pct=record.crowd_pnl_pct, hold_pct=record.buy_and_hold_pct, mm_pnl_usd=record.mm_pnl_usd)
    return card
