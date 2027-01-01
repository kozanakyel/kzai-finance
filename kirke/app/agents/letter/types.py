"""What the letter's agents return, and the four shapes.

The week's finding picks the shape; the shape sets what the main picture must do. Nothing sets or
counts a length: the parts give the letter its size.
Code turns the output into a Publication, so storing, publishing and the list of issues stay as they are.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from pydantic import BaseModel, Field

from app.documents.types import KeyNumber, NewsEvent, Publication, Section, Shape


@dataclass(frozen=True)
class ShapeRule:
    pictures: tuple[int, int]
    label: str


SHAPES: dict[str, ShapeRule] = {
    "reconstruction": ShapeRule((3, 5), "The week, step by step"),
    "who_moved_whom": ShapeRule((3, 5), "Who moved whom"),
    "the_test": ShapeRule((3, 5), "A claim, tested"),
    "one_page": ShapeRule((3, 4), "The week on one page"),
}


# The families of behaviour a letter can be about. Two weeks in a row share one only when the press had one dominant
# story (app/agents/guards/letter.py).
Behaviour = Literal["social_influence", "loss_and_risk", "belief_and_action", "rules_and_commitment", "attention_and_news",
                    "overreaction", "inaction_and_patience", "disagreement", "confidence_and_self_judgement"]


class Quote(BaseModel):
    words: str = Field(description="Copied letter for letter from a journal, message or read_note returned by query_record; one or two short sentences")
    who: str = Field(description="Temperament and day, e.g. 'A FOMO trader, 21 December, after buying'")
    evidence: str = Field(description="The evidence id of the row that holds it, e.g. 'E12'")

    @property
    def printed(self) -> str:
        words, key = self.words.strip(' “”"'), self.evidence.strip("[]")
        return f"“{words}” [{key}]"


class Part(BaseModel):
    heading: str = Field(description="A claim, at most 70 characters")
    paragraphs: list[str] = Field(min_length=1, max_length=4, description="Plain prose; every figure with its citation [E..]")
    pictures: list[str] = Field(default_factory=list, max_length=3, description="Ids of pictures drawn in this run, placed after the paragraphs")
    quote: Quote | None = None


class Paper(BaseModel):
    """Only when a paper read in full in this run studies the week's mechanism and our data can speak to it."""

    found: str = Field(description="What the authors found, in one or two sentences naming them and the year, with its citation [E..]")
    beside_ours: str = Field(description="How this week's data agree or disagree, and what one week of a simulation cannot show")


class LetterOutput(BaseModel):
    """The finished letter. Code renders the page, the PDF and the mail."""

    shape: Shape
    finding: str = Field(description="The week's finding in one plain sentence")
    behaviour: Behaviour = Field(description="The family the finding belongs to, judged by what the title claims")
    mechanism: str = Field(description="The behavioural mechanism by its name in the literature, e.g. 'herding'")
    title: str = Field(description="The finding as a headline a stranger understands, at most 80 characters")
    dek: str = Field(description="One or two sentences: the main figure, cited, and why it matters")
    market_scene: str | None = Field(default=None, description="A cited opening on the real market, dated news and the question they raise. Required for long letters.")
    summary: list[str] = Field(min_length=3, max_length=3, description="Three short lines under the dek, one sentence each: "
                               "what happened, how the crowd read it and what it did, what stays open")
    events: list[NewsEvent] = Field(default_factory=list, max_length=3, description="One to three dated headlines of this week to mark on the price chart")
    hero: str = Field(description="The id of the main picture; its position depends on the shape")
    parts: list[Part] = Field(min_length=1, max_length=4)
    paper: Paper | None = None
    market: list[KeyNumber] = Field(min_length=3, max_length=4, description="The week's real market in three or four numbers")
    last_check: str | None = Field(default=None, description="One or two sentences: last week's conditions and how they turned out, cited")
    watch: list[str] = Field(min_length=1, max_length=2, description="What would prove the finding wrong or right next week, checkable")


class Challenge(BaseModel):
    """What the sceptic returns about a proposed finding."""

    verdict: Literal["holds", "holds_if_narrowed", "fails"]
    dull_explanation: str = Field(description="The most ordinary explanation that could produce the same numbers, and whether the record rules it out")
    checks: list[str] = Field(description="What you queried and what it returned, with figures and evidence ids", min_length=1, max_length=6)
    fair_wording: str = Field(description="The strongest sentence the record supports")
    must_say: list[str] = Field(default_factory=list, max_length=3, description="Limits the letter has to state")


def assemble(output: LetterOutput) -> Publication:
    """The letter as the Publication every later step knows."""
    sections = [Section(id=f"s{i}", title=p.heading, paragraphs=p.paragraphs, charts=p.pictures, side="both",
                        pull_quote=p.quote.printed if p.quote else None,
                        pull_quote_by=p.quote.who if p.quote else None)
                for i, p in enumerate(output.parts, 1)]
    if output.paper:
        sections.append(Section(id="paper", title="Research that meets this finding", side="context", box=True,
                                paragraphs=[output.paper.found, output.paper.beside_ours]))
    return Publication(tier="weekly_issue", shape=output.shape, market_scene=output.market_scene, summary=output.summary,
                       events=output.events, title=output.title, dek=output.dek, hero=output.hero,
                       sections=sections, key_numbers=output.market, watch=output.watch, last_check=output.last_check)
