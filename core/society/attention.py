"""Attention: who looks today (plan 019 stage 5). Pure, seeded.

Real people do not open the app every day. Each person has a base probability of
looking and a higher one when something calls for it (``Attention`` in their yaml).
What counts as "something calls for it" is the arena's business — for BTC a big move,
a losing position or boredom (``core/crowd/attention.py``); this layer only turns that
into a probability and draws. The draw is seeded by population, code and day, so a
replay wakes the same people and a re-test sample of the same day asks the same people.

A person without an attention block always looks.
"""
from __future__ import annotations

import random

from core.society.seeds import seed_namespace
from datetime import date
from typing import Optional

from core.society.models import Attention


def attention_from_traits(traits: dict) -> Optional[Attention]:
    block = traits.get("attention")
    return Attention.model_validate(block) if block else None


def is_bored(quiet_days: int, traits: dict) -> bool:
    """More quiet days than the person's patience."""
    patience = traits.get("patience_days")
    try:
        patience = int(patience) if patience is not None else None
    except (TypeError, ValueError):
        patience = None
    return patience is not None and quiet_days >= patience


def look_probability(attention: Optional[Attention], alarmed: bool) -> float:
    if attention is None:
        return 1.0
    return attention.big_move if alarmed else attention.base


def looks_today(population_id: str, code: str, day: date, attention: Optional[Attention], alarmed: bool) -> bool:
    """The seeded draw. Deterministic for (population, code, day)."""
    p = look_probability(attention, alarmed)
    if p >= 1.0:
        return True
    if p <= 0.0:
        return False
    return random.Random(f"{seed_namespace(population_id)}:{code}:{day.isoformat()}:attention").random() < p


__all__ = ["attention_from_traits", "is_bored", "look_probability", "looks_today"]
