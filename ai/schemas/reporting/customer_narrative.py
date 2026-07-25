"""Narrative sections of the customer behavioral report (plan 011).

The LLM writes prose only — every number it mentions was pre-computed by
``ai/chains/customer_report_chain.py`` and handed to it as a fact. The schema
therefore carries no numeric fields of its own.
"""
from __future__ import annotations

from pydantic import BaseModel, Field


class CustomerNarrative(BaseModel):
    """Prose sections for the customer PDF, in one language."""

    executive_summary: str = ""
    market_reading: str = ""
    # Must discuss the market-maker and game-theory analyses explicitly —
    # they are the report's centerpiece (plan 011 §1).
    simulation_reading: str = ""
    engine_reading: str = ""
    observations: list[str] = Field(default_factory=list)
    # Research observations, never trade signals ("not financial advice").
    recommendations: list[str] = Field(default_factory=list)
    risk_note: str = ""

    language: str = "en"
    # True when the LLM call failed and the deterministic template filled in.
    fallback: bool = False
