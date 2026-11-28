"""What the main agent hands a desk, and what a desk hands back.

A desk is a Haiku agent with its own tools. It reads the raw data itself and returns only typed,
compressed findings: value, comparison, date, evidence ids. The main agent never reads raw tables.
"""
from __future__ import annotations

from datetime import date
from typing import Literal

from pydantic import BaseModel, Field

from app.charts.kinds import ChartKind

DeskName = Literal["crowd", "bitcoin_chain", "ethereum", "flows", "derivatives", "macro", "news"]
DESKS: tuple[str, ...] = ("crowd", "bitcoin_chain", "ethereum", "flows", "derivatives", "macro", "news")


class DeskBrief(BaseModel):
    """A complete task for one desk. The desk sees only this, never the reader's question."""

    desk: DeskName
    objective: str = Field(description="What you need to know from this desk and why, in two or three sentences")
    questions: list[str] = Field(min_length=1, max_length=6, description="Concrete questions the desk must answer")
    window_start: date = Field(description="First day the desk should look at")
    window_end: date = Field(description="Last day the desk should look at")
    boundaries: str | None = Field(default=None, description="What the desk should not cover")
    max_tool_calls: int = Field(default=6, ge=1, le=12, description="Tool calls this desk may make")


class Finding(BaseModel):
    statement: str = Field(description="One sentence: the fact, its number and what it is compared with")
    figure: str | None = Field(default=None, description="The headline figure as it should be printed, e.g. '-$1.6bn' or '62%'")
    as_of: str = Field(description="The day or range the finding covers, YYYY-MM-DD or YYYY-MM-DD..YYYY-MM-DD")
    comparison: str | None = Field(default=None, description="Against what: last week, the one-year median, a percentile")
    evidence: list[str] = Field(min_length=1, description="Evidence ids of the tool results it rests on, e.g. ['E12']")
    weight: Literal["high", "medium", "low"] = "medium"


class ChartIdea(BaseModel):
    chart: ChartKind
    why: str = Field(description="The claim this chart would show")


class DeskReport(BaseModel):
    desk: DeskName
    reading: str = Field(description="Two or three sentences: what this desk's data says about the window")
    findings: list[Finding] = Field(description="Three to ten findings, the strongest first")
    chart_ideas: list[ChartIdea] = Field(default_factory=list, description="Up to three catalogue charts worth drawing")
    gaps: list[str] = Field(default_factory=list, description="What could not be checked, and why")
