"""The analyst's daily note over the crowd's numbers.

Explanation, never prediction. Every field is prose or a list of conditions;
there is no bias, no probability, no target. The chain stores it in
``crowd_runs.payload["narrative"]`` on the same row as the numbers it explains.
"""
from __future__ import annotations

from pydantic import BaseModel, Field

FIXED_DISCLAIMER = "Simulated analysis only. Not financial advice."


class CrowdNarrative(BaseModel):
    market_maker_read: str = ""
    game_theory_read: str = ""
    crowd_read: str = ""
    what_changed: str = ""
    watch_tomorrow: list[str] = Field(default_factory=list)
    crowd_memory: str = ""          # how people will retell today, on a notable day; else empty
    disclaimer: str = FIXED_DISCLAIMER
    model: str = ""
    is_fallback: bool = False
    fallback_reason: str = ""
