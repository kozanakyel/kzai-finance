"""What a crowd thinks, counted without knowing what it holds (plan 020 stage A).

``belief_balance`` rolls each person's ``read`` into head counts, an optionally weighted
balance and the belief that could not be acted on. It knows nothing about money: an arena
that has a stake passes it in as ``weight`` and ``blocked_*_amount`` (``core/crowd`` passes
equity and cash); a crowd without one passes reads only and gets a head balance.
Statistics with nothing to stand on are ``None``, never 0.
"""
from __future__ import annotations

from typing import Optional

from pydantic import BaseModel

READS: tuple[str, ...] = ("bullish", "bearish", "unclear")


class BeliefRow(BaseModel):
    """One person's read and, when the arena has a stake, what it weighs and what blocked it.

    ``read`` outside ``bullish`` / ``bearish`` / ``unclear`` counts as no read.
    ``can_act_for`` / ``can_act_against`` say whether the person could act on a
    for / against read today; ``blocked_*_amount`` is what stays pent up when they could not.
    """

    read: Optional[str] = None
    weight: Optional[float] = None
    can_act_for: bool = True
    can_act_against: bool = True
    blocked_for_amount: Optional[float] = None
    blocked_against_amount: Optional[float] = None


def belief_balance(rows: list[BeliefRow]) -> dict:
    """Head counts, the head balance, the weighted balance and pent-up belief.

    ``belief_balance_heads`` = (for − against) / people with a read. ``belief_balance``
    weights the same difference by ``weight`` over the readers (a missing weight counts
    0); when no reader carries a weight it equals the head balance. Pent-up for / against
    is the blocked amount of readers who could not act on their read; it is ``None`` when
    nobody read or when no reader carries that amount (no stake, nothing pent up). The key
    names are the BTC run's own (``pent_up_buy_usd`` / ``pent_up_sell_usd``) so the arena
    wrapper passes the dict through.
    """
    heads = {"bullish": 0, "bearish": 0, "unclear": 0, "none": 0}
    weight_bull = weight_bear = weight_read = 0.0
    pent_for = pent_against = 0.0
    any_weight = any_for_amount = any_against_amount = False
    for row in rows:
        key = row.read if row.read in READS else "none"
        heads[key] += 1
        if key == "none":
            continue
        w = row.weight
        if w is not None:
            any_weight = True
        if row.blocked_for_amount is not None:
            any_for_amount = True
        if row.blocked_against_amount is not None:
            any_against_amount = True
        weight_read += w or 0.0
        if key == "bullish":
            weight_bull += w or 0.0
            if not row.can_act_for:
                pent_for += row.blocked_for_amount or 0.0
        elif key == "bearish":
            weight_bear += w or 0.0
            if not row.can_act_against:
                pent_against += row.blocked_against_amount or 0.0
    n_read = heads["bullish"] + heads["bearish"] + heads["unclear"]
    heads_balance = round((heads["bullish"] - heads["bearish"]) / n_read, 4) if n_read else None
    if not any_weight:
        weighted = heads_balance
    else:
        weighted = round((weight_bull - weight_bear) / weight_read, 4) if weight_read > 0 else None
    return {
        "heads_bullish": heads["bullish"],
        "heads_bearish": heads["bearish"],
        "heads_unclear": heads["unclear"],
        "heads_no_read": heads["none"],
        "belief_balance_heads": heads_balance,
        "belief_balance": weighted,
        "pent_up_buy_usd": round(pent_for, 2) if n_read and any_for_amount else None,
        "pent_up_sell_usd": round(pent_against, 2) if n_read and any_against_amount else None,
    }


__all__ = ["BeliefRow", "READS", "belief_balance"]
