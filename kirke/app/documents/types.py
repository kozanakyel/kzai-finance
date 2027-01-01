"""The shape of everything Kirke publishes: one model for every kind of answer.

The main agent returns a :class:`Publication`. Headings, the order of the sections and their
number are its decision and its writers'; there is no fixed template. Code then renders the page,
prints the PDF when the tier calls for one, and stores both in R2.

Text is plain prose with light marks: ``**bold**``, ``*italic*`` and citations ``[E12]`` that name
evidence rows of the run. A chart is placed by its id (``c3``) from ``draw_chart``.
"""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

from app.charts.kinds import ChartKind
from app.agents.desks.types import DeskName

Tier = Literal["short_answer", "short_analysis", "medium_report", "long_report", "weekly_issue"]
TIERS: tuple[str, ...] = ("short_answer", "short_analysis", "medium_report", "long_report", "weekly_issue")
Side = Literal["crowd", "market", "both", "context"]
# The weekly letter's shapes: the week's finding picks one (app/agents/letter/types.py).
Shape = Literal["reconstruction", "who_moved_whom", "the_test", "one_page"]

# Tiers that are printed to PDF as well as a page.
PRINTED_TIERS = ("medium_report", "long_report", "weekly_issue")


class ChartRef(BaseModel):
    """A chart drawn in this run, as the writers and the page refer to it."""

    id: str = Field(description="The chart id to place in a section, e.g. 'c3'")
    kind: ChartKind | Literal["picture"]       # picture: designed by the letter's agent (app/charts/picture.py)
    title: str = Field(description="The chart's title: a claim, not a label")
    reading: str = Field(description="One line under the chart: how to read it")
    evidence: str = Field(description="The evidence id of the rows the chart drew, e.g. 'E40'")
    also: list[str] = Field(default_factory=list, description="Further evidence ids a picture of several tables drew")
    svg_key: str | None = None
    png_key: str | None = None


class SectionBrief(BaseModel):
    """What the main agent asks one writer for."""

    id: str = Field(description="Section id, s1, s2, ... in reading order")
    purpose: str = Field(description="What this section must establish for the reader")
    angle: str | None = Field(default=None, description="The claim the section argues or tests")
    desks: list[DeskName] = Field(default_factory=list, description="Whose findings to lean on")
    must_use: list[str] = Field(default_factory=list, description="Evidence ids that must appear")
    charts: list[ChartKind] = Field(default_factory=list, max_length=2, description="Catalogue charts to draw for it, at most two")
    words: int = Field(default=300, ge=80, le=900, description="Target length in words")
    side: Side = "both"


class Section(BaseModel):
    id: str
    title: str = Field(description="The section's heading, written by its writer: a claim, at most 80 characters")
    kicker: str | None = Field(default=None, description="A short label above the heading, e.g. 'The crowd' or 'On chain'")
    paragraphs: list[str] = Field(min_length=1, description="The body: plain prose, every figure with its citation [E..]")
    charts: list[str] = Field(default_factory=list, description="Ids of charts drawn in this run, placed after the text")
    pull_quote: str | None = Field(default=None, description="One line worth setting large: a crowd voice by temperament, or the key line")
    pull_quote_by: str | None = Field(default=None, description="Who said it, by temperament and day; only for a quoted voice")
    box: bool = Field(default=False, description="Set apart from the argument, like the letter's note on a paper")
    side: Side = "both"


class KeyNumber(BaseModel):
    value: str = Field(description="As printed, e.g. '-$1.6bn' or '62%'")
    label: str = Field(description="What it is, in a few words")
    note: str | None = Field(default=None, description="The comparison, e.g. 'third weekly outflow in a row'")
    evidence: list[str] = Field(min_length=1)


class NewsEvent(BaseModel):
    """A dated headline, numbered on the letter's price chart and told under it."""

    date: str = Field(description="The day the press reported it, YYYY-MM-DD")
    what: str = Field(description="What was reported, by whom, in one short line, e.g. 'NSA warns that AI could weaken encryption (Reuters)'")
    evidence: str = Field(description="The evidence id of the row that holds the headline, e.g. 'E12'")


class Publication(BaseModel):
    """What the main agent returns: the whole piece, ready to render."""

    tier: Tier
    shape: Shape | None = Field(default=None, description="A weekly letter's shape; empty for every other piece")
    market_scene: str | None = None
    summary: list[str] = Field(default_factory=list, description="A letter's three lines under the dek")
    events: list[NewsEvent] = Field(default_factory=list, description="The headlines marked on a letter's price chart")
    hero: str | None = Field(default=None, description="The chart id of a letter's main picture, under the dek")
    last_check: str | None = Field(default=None, description="A letter's line on last week's conditions")
    title: str = Field(description="The headline: a claim the piece supports, at most 90 characters")
    dek: str = Field(description="One or two sentences under the title")
    answer: str | None = Field(default=None, description="The answer itself for a short answer (at most 150 words) "
                                                         "or the bottom line of a short analysis")
    key_numbers: list[KeyNumber] = Field(default_factory=list, max_length=6)
    sections: list[Section] = Field(default_factory=list)
    watch: list[str] = Field(default_factory=list, max_length=5,
                             description="What would change the reading: conditions to check next week")
    reframed_note: str | None = Field(default=None, description="When the question asked for advice or a forecast: "
                                                                "what was answered instead, in one sentence")


class Problem(BaseModel):
    section_id: str | None = Field(description="The section it concerns; null for the whole piece")
    kind: Literal["repetition", "contradiction", "unsupported_number", "missing_citation", "wrong_figure",
                  "off_brief", "tone", "length", "missing_story"]
    text: str = Field(description="What is wrong, quoting the words")
    fix: str = Field(description="How to fix it")


class EditorNotes(BaseModel):
    verdict: Literal["ready", "fix"]
    problems: list[Problem] = Field(default_factory=list)
