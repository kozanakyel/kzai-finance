"""What Studio's tools and sub-agents hand back. The UI draws a card from each (studio/src/parts)."""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class Point(BaseModel):
    x: str = Field(description="the x value: a date YYYY-MM-DD, a label, or a number as text")
    y: float


class Series(BaseModel):
    name: str = Field(description="what the line or bars are, e.g. 'Net flow, panic sellers ($)'")
    points: list[Point] = Field(max_length=400)
    evidence: str | None = Field(default=None, description="the evidence id (E12) or source the numbers came from")


class SubAgentAnswer(BaseModel):
    """The KZAI sub-agent's answer to one brief."""

    answer: str = Field(description="the finding first, at most 150 words, with evidence ids")
    evidence: list[str] = Field(default_factory=list)
    series: list[Series] = Field(default_factory=list, max_length=2)


class Source(BaseModel):
    title: str
    url: str


class ResearchAnswer(BaseModel):
    """The research sub-agent's report on one task."""

    answer: str = Field(description="the result first, at most 200 words")
    sources: list[Source] = Field(default_factory=list)
    files: list[str] = Field(default_factory=list, description="ids of files made with write_file")
    plots: list[str] = Field(default_factory=list, description="ids of plots made with plot")


class Stat(BaseModel):
    label: str
    value: str = Field(description="the figure as shown, e.g. '$207K', '64%', '0.18'")
    note: str | None = Field(default=None, description="one short line: the window, the unit or the change")
    evidence: str | None = None


PlotKind = Literal["line", "bar"]
