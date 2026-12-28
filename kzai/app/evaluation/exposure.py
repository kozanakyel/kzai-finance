"""The crowd's money against a passive wallet with the same share of the coin. Pure, free.

Holding only the coin is a harsh or a generous yardstick for a crowd that keeps about half
its money in cash: in a falling window the cash alone looks like skill. So this asks the
narrower question. A passive wallet starts with the crowd's starting money, receives the
same deposits on the same days and keeps one fixed share in the coin, the crowd's own
average over the window, reset to that share at every close, with no fees. What is left
between the two is when the crowd held more or less, minus what its trading cost.

It is a hindsight comparison: the average share is only known once the window is over, so
nobody could have chosen this wallet on the first day. It is not a strategy.

Both sides are marked to the ledger's own closes (``CrowdRunRecord.close``), the prices the
people's wallets were marked at. The move after a day belongs to that day's mode, as on the
scorecard, so replayed and live days are also scored apart.
"""
from __future__ import annotations

from datetime import date

from pydantic import BaseModel

from app.crowd.models import CrowdRunRecord
from app.people.models import PersonaDayRecord


class ExposureMatch(BaseModel):
    """P&L on both sides is net of deposits and divided by the same starting money."""

    scope: str                           # all | live | replay
    first_day: date
    last_day: date                       # the last day whose wallets are in the window
    n_moves: int                         # close-to-close moves the wallets were held through
    avg_asset_share: float               # 0..1, mean over the days that carry a move
    start_equity_usd: float              # before the first day's deposit
    deposits_usd: float
    crowd_pnl_pct: float
    matched_pnl_pct: float


class _Day(BaseModel):
    """The crowd's wallets on one day, added up."""

    day: date
    mode: str
    close: float
    before_usd: float                    # at this close, before today's deposits and orders
    deposit_usd: float
    after_usd: float
    asset_share: float


def _sum_days(scored: list[CrowdRunRecord], persona_days: list[PersonaDayRecord]) -> list[_Day]:
    by_run: dict = {}
    for d in persona_days:
        by_run.setdefault(d.run_id, []).append(d)
    out = []
    for run in scored:
        rows = by_run.get(run.run_id, [])
        after = sum(d.state_after.equity_usd for d in rows)
        if not run.close or after <= 0:
            continue
        deposits = sum(d.deposit_usd for d in rows)
        out.append(_Day(
            day=run.simulation_date, mode=run.mode, close=run.close,
            before_usd=sum(d.state_before.equity_usd for d in rows) - deposits, deposit_usd=deposits,
            after_usd=after, asset_share=sum(d.state_after.units for d in rows) * run.close / after,
        ))
    return out


def _match(days: list[_Day], first: int, last: int, scope: str) -> ExposureMatch | None:
    """Wallets of ``days[first..last]``, held to the close after ``last`` when there is one."""
    end = min(last + 1, len(days) - 1)
    held = days[first:end]
    start = days[first].before_usd
    if not held or start <= 0:
        return None
    share = sum(d.asset_share for d in held) / len(held)
    wallet = start + days[first].deposit_usd
    for i in range(first + 1, end + 1):
        wallet *= 1 + share * (days[i].close / days[i - 1].close - 1)
        if i <= last:
            wallet += days[i].deposit_usd
    deposits = sum(d.deposit_usd for d in days[first:last + 1])
    crowd_end = days[end].before_usd if end > last else days[last].after_usd
    return ExposureMatch(
        scope=scope, first_day=days[first].day, last_day=days[last].day, n_moves=len(held),
        avg_asset_share=round(share, 4), start_equity_usd=round(start, 2), deposits_usd=round(deposits, 2),
        crowd_pnl_pct=round((crowd_end - start - deposits) / start * 100, 3),
        matched_pnl_pct=round((wallet - start - deposits) / start * 100, 3),
    )


def exposure_matches(scored: list[CrowdRunRecord], persona_days: list[PersonaDayRecord]) -> list[ExposureMatch]:
    """The whole window first, then each mode on its own when the record has more than one.

    ``scored`` is one run per day, oldest first. A mode whose days are not one unbroken
    stretch is left out: its wallets were moved by the other mode's days in between."""
    days = _sum_days(scored, persona_days)
    if len(days) < 2:
        return []
    out = [_match(days, 0, len(days) - 1, "all")]
    modes = list(dict.fromkeys(d.mode for d in days))
    if len(modes) > 1:
        for mode in modes:
            at = [i for i, d in enumerate(days) if d.mode == mode]
            if at[-1] - at[0] + 1 == len(at):
                out.append(_match(days, at[0], at[-1], mode))
    return [m for m in out if m is not None]
