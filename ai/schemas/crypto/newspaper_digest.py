"""Distilled per-theme digest of a day's multi-source newspaper (plan 014).

``NEWSPAPER_THEMES`` pins the six theme keys — they are the ``NewspaperQueries``
field names, and the per-archetype section map in ``ai/config/simulation_config.py``
and the ``daily_newspapers.digest`` JSONB keys must all stay on this exact set.
"""

from __future__ import annotations

from typing import Optional

from pydantic import BaseModel

# Order matters only for display; membership is the contract.
NEWSPAPER_THEMES: tuple[str, ...] = (
    "macro_economic",
    "regulatory_political",
    "market_analysis",
    "geopolitical_global",
    "technical_trading",
    "social_pulse",
)


class NewspaperDigest(BaseModel):
    """One condensed entry per theme, written by the distillation LLM call.

    Every field is nullable by the repo-wide rule: a theme whose source failed
    or contained nothing usable stays ``None`` — never an invented placeholder
    like "no significant news".
    """

    macro_economic: Optional[str] = None
    regulatory_political: Optional[str] = None
    market_analysis: Optional[str] = None
    geopolitical_global: Optional[str] = None
    technical_trading: Optional[str] = None
    social_pulse: Optional[str] = None

    def filled_count(self) -> int:
        return sum(1 for t in NEWSPAPER_THEMES if getattr(self, t) is not None)
