"""Attention: who looks at the market today (plan 019 stage 5). Pure, seeded.

Real people do not open the app every day. Each person has a base probability of
looking and a higher one on a big move (``Attention`` in their yaml); a losing
position and boredom (more quiet days than their ``patience_days``) raise it to the
big-move level. The draw is seeded by population, code and day, so a replay wakes the
same people and a re-test sample of the same day asks the same people.

A person without an attention block (every ``btc-v1`` person) always looks. Reflexes run
before this: a stop fires whether or not its owner looked.
"""
from __future__ import annotations

import random
from datetime import date
from typing import Optional

from core.domain.crowd import PersonaState
from core.domain.persona_home import Attention


def attention_from_traits(traits: dict) -> Optional[Attention]:
    block = traits.get("attention")
    return Attention.model_validate(block) if block else None


def is_bored(state: PersonaState, traits: dict) -> bool:
    """More quiet days than the person's patience."""
    patience = traits.get("patience_days")
    try:
        patience = int(patience) if patience is not None else None
    except (TypeError, ValueError):
        patience = None
    return patience is not None and state.days_since_trade >= patience


def look_probability(attention: Optional[Attention], state: PersonaState, abs_move_pct: float, traits: dict) -> float:
    if attention is None:
        return 1.0
    losing = (state.unrealized_pnl_pct is not None and state.unrealized_pnl_pct < 0) or state.losing_streak >= 2
    if abs_move_pct >= attention.move_pct or losing or is_bored(state, traits):
        return attention.big_move
    return attention.base


def looks_today(
    population_id: str, code: str, day: date, attention: Optional[Attention], state: PersonaState,
    abs_move_pct: float, traits: dict,
) -> bool:
    """The seeded draw. Deterministic for (population, code, day)."""
    p = look_probability(attention, state, abs_move_pct, traits)
    if p >= 1.0:
        return True
    if p <= 0.0:
        return False
    return random.Random(f"{population_id}:{code}:{day.isoformat()}:attention").random() < p


__all__ = ["attention_from_traits", "is_bored", "look_probability", "looks_today"]
