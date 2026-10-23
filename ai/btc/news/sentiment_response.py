"""Pydantic response schema for the sentiment-analysis LLM output."""
from __future__ import annotations

from pydantic import BaseModel, Field


class SentimentResponse(BaseModel):
    """Structured sentiment scores returned by the LLM (JSON mode)."""

    politics_score: float = Field(default=0.0, ge=-1.0, le=1.0)
    fed_score: float = Field(default=0.0, ge=-1.0, le=1.0)
    trader_score: float = Field(default=0.0, ge=-1.0, le=1.0)
    bitcoin_score: float = Field(default=0.0, ge=-1.0, le=1.0)
    overall_score: float = Field(default=0.0, ge=-1.0, le=1.0)
    explanation: str = ""
