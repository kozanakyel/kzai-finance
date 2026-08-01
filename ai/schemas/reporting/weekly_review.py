"""Narrative sections of the weekly evaluation review (plan 013).

Same contract as the daily ``CustomerNarrative``: the LLM writes prose only.
Every number it mentions was pre-computed by ``ai/chains/weekly_report_chain.py``
from the weekly digest and handed over as a fact — the schema carries no
numeric fields of its own.
"""
from __future__ import annotations

from pydantic import BaseModel, Field


class WeeklyReview(BaseModel):
    """Prose sections for the weekly report, in one language."""

    # One-line summary of the week — verdict quality first, price move second.
    headline: str = ""
    # What the simulation said day by day vs what the market did. Must name the
    # misses explicitly — a review that only quotes hits is the black box this
    # product exists to replace.
    week_reviewed: str = ""
    # The behavioral story: who was crowded, which trap/liquidity calls resolved
    # or failed, what the market-maker view got right or wrong.
    behavioral_story: str = ""
    # Next week's setup from the latest stored scenarios, MM incentive view and
    # game-theory read. Framed as scenarios with invalidation conditions,
    # never as a single prediction.
    next_week_outlook: str = ""
    watch_items: list[str] = Field(default_factory=list)
    risk_note: str = ""

    language: str = "en"
    # True when the LLM call failed and the deterministic template filled in.
    fallback: bool = False
