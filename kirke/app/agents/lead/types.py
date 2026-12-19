"""What the main agent returns, and the numbers of each answer size.

The main agent does not retype the writers' sections: it returns their ids in reading order, plus
any sections it wrote itself (the opening of a weekly issue, the body of a short analysis). Code
assembles the final Publication from both.
"""
from __future__ import annotations

from dataclasses import dataclass

from pydantic import BaseModel, Field

from app.documents.types import KeyNumber, Publication, Section, Tier


@dataclass(frozen=True)
class TierRule:
    max_desks: int
    max_tool_calls: int          # per desk
    words: tuple[int, int]       # the answer's words for a short answer; the sections' words otherwise
    sections: tuple[int, int]
    charts: tuple[int, int]
    writers: bool                # Haiku writers write the sections


TIER_RULES: dict[str, TierRule] = {
    "short_answer": TierRule(max_desks=1, max_tool_calls=3, words=(20, 150), sections=(0, 0), charts=(0, 0), writers=False),
    "short_analysis": TierRule(max_desks=3, max_tool_calls=5, words=(300, 700), sections=(1, 3), charts=(0, 1), writers=False),
    "medium_report": TierRule(max_desks=5, max_tool_calls=8, words=(1500, 2500), sections=(3, 6), charts=(3, 6), writers=True),
    "long_report": TierRule(max_desks=7, max_tool_calls=10, words=(3000, 6000), sections=(6, 10), charts=(4, 10), writers=True),
    "weekly_issue": TierRule(max_desks=7, max_tool_calls=13, words=(1800, 3000), sections=(5, 10), charts=(10, 14), writers=True),
}


class LeadOutput(BaseModel):
    """Your finished piece. Code renders it, prints it when the tier is printed, stores it and mails the owner."""

    tier: Tier = Field(description="The size you assessed")
    title: str = Field(description="The headline: a claim the piece supports, at most 90 characters")
    dek: str = Field(description="One or two sentences under the title")
    answer: str | None = Field(default=None, description="short_answer: the whole answer, at most 150 words, every figure "
                                                         "cited [E..]. short_analysis: the bottom line in two or three sentences. "
                                                         "Reports and the weekly: the 'In short' block, three to five short "
                                                         "paragraphs (one finding each, cited), separated by blank lines")
    key_numbers: list[KeyNumber] = Field(default_factory=list, max_length=6,
                                         description="Up to six figures from the fact pool, each with its evidence ids")
    section_order: list[str] = Field(default_factory=list,
                                     description="Every section in reading order, by id: the writers' sections (s1, s2, ...) "
                                                 "and your own (o1, o2, ...)")
    own_sections: list[Section] = Field(default_factory=list,
                                        description="Sections you wrote yourself, ids o1, o2, ...: the opening of a weekly issue "
                                                    "or a report, or the one to three sections of a short analysis")
    watch: list[str] = Field(default_factory=list, max_length=5,
                             description="Conditions that would change the reading, to check next week")
    reframed_note: str | None = Field(default=None, description="When the question asked for advice or a forecast: what "
                                                                "was answered instead, in one sentence")


def assemble(output: LeadOutput, written: dict[str, Section]) -> tuple[Publication, list[str]]:
    """The final Publication, and the ids in ``section_order`` that name no section."""
    own = {s.id: s for s in output.own_sections}
    order = output.section_order or [*own, *written]
    missing = [sid for sid in order if sid not in own and sid not in written]
    sections = [own.get(sid) or written[sid] for sid in order if sid in own or sid in written]
    publication = Publication(tier=output.tier, title=output.title, dek=output.dek, answer=output.answer,
                              key_numbers=output.key_numbers, sections=sections, watch=output.watch,
                              reframed_note=output.reframed_note)
    return publication, missing
