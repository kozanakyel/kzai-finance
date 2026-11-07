"""What makes a BTC holder look today (plan 019 stage 5). Pure.

The society layer draws who looks (``core/society/attention.py``); this module says
when a person is *alarmed* in this arena: the day's move is past their ``move_pct``,
their position is losing, or they are bored (more quiet days than their patience).
An alarmed person looks with their ``big_move`` probability. Reflexes run before
this: a stop fires whether or not its owner looked.
"""
from __future__ import annotations

from datetime import date
from typing import Optional

from core.crowd.models import PersonaState
from core.society import attention as society
from core.society.models import Attention


def is_bored(state: PersonaState, traits: dict) -> bool:
    """More quiet days since the last filled order than the person's patience."""
    return society.is_bored(state.days_since_trade, traits)


def alarmed(attention: Optional[Attention], state: PersonaState, abs_move_pct: float, traits: dict) -> bool:
    if attention is None:
        return False
    losing = (state.unrealized_pnl_pct is not None and state.unrealized_pnl_pct < 0) or state.losing_streak >= 2
    return abs_move_pct >= attention.move_pct or losing or is_bored(state, traits)


def look_probability(attention: Optional[Attention], state: PersonaState, abs_move_pct: float, traits: dict) -> float:
    return society.look_probability(attention, alarmed(attention, state, abs_move_pct, traits))


def looks_today(
    population_id: str, code: str, day: date, attention: Optional[Attention], state: PersonaState,
    abs_move_pct: float, traits: dict,
) -> bool:
    """The society's seeded draw, with this arena's alarm."""
    return society.looks_today(population_id, code, day, attention, alarmed(attention, state, abs_move_pct, traits))


__all__ = ["alarmed", "is_bored", "look_probability", "looks_today"]
