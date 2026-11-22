"""People together: who is connected to whom, who looks today and what they say to each other.

No money here. Words never move money: a ``PersonaMessage`` reaches the people who follow
its author, its named friend or its group, and nothing else.
"""
from __future__ import annotations

from datetime import date, datetime
from typing import Optional
from uuid import UUID, uuid4

from pydantic import BaseModel, Field


class Social(BaseModel):
    """Who this person reads, talks to and sits with."""

    follows: list[str] = Field(default_factory=list)
    friends: dict[str, str] = Field(default_factory=dict)   # code -> one-line relationship
    groups: list[str] = Field(default_factory=list)


class PersonaRelation(BaseModel):
    """One change in who reads whom, appended to ``persona_relations`` and never rewritten.
    ``kind`` is "follow" or "unfollow"; a person's follows on a day are their seed list from
    ``persona.yaml`` with every earlier row applied in order."""

    id: UUID = Field(default_factory=uuid4)
    run_id: Optional[UUID] = None
    population_id: str = ""
    symbol: str = ""
    simulation_date: date
    persona_code: str
    other_code: str
    kind: str
    reason: str = ""
    created_at: datetime = Field(default_factory=datetime.utcnow)


class SocietyMemory(BaseModel):
    """What the society remembers: a day the crowd will talk about (``event``) or a month.
    Append-only in ``society_memories``; nothing is deleted."""

    id: UUID = Field(default_factory=uuid4)
    run_id: Optional[UUID] = None
    population_id: str = ""
    symbol: str = ""
    kind: str
    period_start: date
    period_end: date
    text: str
    facts: dict = Field(default_factory=dict)
    created_at: datetime = Field(default_factory=datetime.utcnow)


class PersonaWake(BaseModel):
    """One person at one wake-up: whether they looked, how they felt, what they did and wrote.
    Words only. Append-only in ``persona_wakes``; posts and messages written here reach the
    feeds of the next wake and of the close."""

    id: UUID = Field(default_factory=uuid4)
    population_id: str = ""
    symbol: str = ""
    simulation_date: date
    slot: str                                   # "wake-0800" | "wake-1600" (UTC)
    persona_code: str
    local_time: str = ""
    doing: str = ""                             # their day-plan slot at that hour
    looked: bool = False
    mood: str = ""
    action: str = ""
    probabilities: dict = Field(default_factory=dict)
    note: str = ""
    expected: Optional[str] = None              # what they expect for tonight's close: up, down, flat, unsure
    post: Optional[str] = None
    dms: list[dict] = Field(default_factory=list)
    follow: Optional[dict] = None
    unfollow: Optional[dict] = None
    answered_by: str = ""
    tokens_in: int = 0
    tokens_out: int = 0
    cost_usd: float = 0.0
    created_at: datetime = Field(default_factory=datetime.utcnow)


class Attention(BaseModel):
    """Probability this person looks at the market today."""

    base: float = Field(ge=0.0, le=1.0)
    big_move: float = Field(ge=0.0, le=1.0)
    move_pct: float = Field(default=3.0, gt=0)


class PersonaMessage(BaseModel):
    """A public post, a friend DM or a group message written during a round; stored
    append-only in ``persona_messages`` and read back as the recipients' feed (Round A
    posts reach Round B the same day, everything else next day)."""

    id: UUID = Field(default_factory=uuid4)
    run_id: Optional[UUID] = None
    population_id: str = ""
    symbol: str = ""
    simulation_date: Optional[date] = None
    round: str = "A"                    # "A" | "B" | "evening"
    sender: str
    kind: str = Field(pattern="^(post|dm|group)$")
    recipient: Optional[str] = None     # a code for a dm, a group name for a group message, None for a post
    text: str
    reply_to: Optional[UUID] = None
    grounded: bool = True
    created_at: datetime = Field(default_factory=datetime.utcnow)


__all__ = ["Attention", "PersonaMessage", "PersonaRelation", "PersonaWake", "Social", "SocietyMemory"]
