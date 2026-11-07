"""Domain models of the society layer: who a person is connected to, when they look,
what they say and what they come to believe. No money here — a wallet, an order or a
price belongs to an arena (``core/crowd``) that sits on top of this layer.

Words never move money: a ``PersonaMessage`` reaches the people who follow its author,
its named friend or its group, and a ``PersonaBelief`` enters the prompt stack only.
"""
from __future__ import annotations

from datetime import date, datetime
from typing import Optional
from uuid import UUID, uuid4

from pydantic import BaseModel, Field


class Person(BaseModel):
    """One person in a population, without a stake (plan 020 stage A).

    What every arena needs: who they are, which model speaks for them and where their
    home folder is. An arena subclasses it with its stake (``core.crowd.models.Persona``
    adds the symbol, the wallet and what they read).
    """

    population_id: str
    persona_code: str            # "FOMO-03", "WHALE-01"
    model_provider: str          # "openai" | "anthropic" ("groq" in historical rows)
    model: str
    reasoning_effort: Optional[str] = None
    traits: dict = Field(default_factory=dict)
    created_at: datetime = Field(default_factory=datetime.utcnow)
    # Plan 019 stage 1: the person's home folder. None for a population minted from
    # the RNG stream before folders existed; the folder is the source once synced.
    subtype: Optional[str] = None
    home_path: Optional[str] = None
    card_hash: Optional[str] = None

    @property
    def model_key(self) -> str:
        return f"{self.model_provider}:{self.model}"


class Social(BaseModel):
    """Who this person reads, talks to and sits with (stage 5)."""

    follows: list[str] = Field(default_factory=list)
    friends: dict[str, str] = Field(default_factory=dict)   # code -> one-line relationship
    groups: list[str] = Field(default_factory=list)


class Attention(BaseModel):
    """Probability this person looks at the market today (stage 5)."""

    base: float = Field(ge=0.0, le=1.0)
    big_move: float = Field(ge=0.0, le=1.0)
    move_pct: float = Field(default=3.0, gt=0)


class Evidence(BaseModel):
    """One checkable item behind a decision (plan 019 stage 3): a verbatim quote from a
    page or post the person was shown, or a number from a named input field."""

    source: str
    quote: Optional[str] = None
    value: Optional[float | int | str] = None


class DirectMessage(BaseModel):
    to: str
    text: str = Field(max_length=280)


class PersonaMessage(BaseModel):
    """Words, never money (plan 019 stage 5). A public post, a friend DM or a group message
    written during a round; stored append-only in ``persona_messages`` and read back as the
    recipients' feed (Round A posts reach Round B the same day, everything else next day)."""

    id: UUID = Field(default_factory=uuid4)
    run_id: Optional[UUID] = None
    population_id: str = ""
    symbol: str = ""
    simulation_date: Optional[date] = None
    round: str = "A"                    # "A" | "B" | "evening"
    sender: str
    kind: str = Field(pattern="^(post|dm|group)$")
    recipient: Optional[str] = None     # a code for a dm, a group name for a group message, None for a post
    text: str = Field(max_length=280)
    reply_to: Optional[UUID] = None
    grounded: bool = True
    created_at: datetime = Field(default_factory=datetime.utcnow)


class PersonaBelief(BaseModel):
    """One sentence a person wrote about their own trading on a Sunday reflection (plan 019
    stage 6), with the ``my_experience`` fact it was written from. Append-only in
    ``persona_beliefs``; the newest reflection date is the person's current beliefs. Words:
    they enter the prompt stack and never the ledger."""

    id: UUID = Field(default_factory=uuid4)
    run_id: Optional[UUID] = None
    population_id: str = ""
    persona_code: str = ""
    symbol: str = ""
    simulation_date: Optional[date] = None
    text: str = Field(max_length=280)
    from_fact: str
    note: Optional[str] = None
    created_at: datetime = Field(default_factory=datetime.utcnow)


__all__ = ["Attention", "DirectMessage", "Evidence", "PersonaBelief", "PersonaMessage", "Social"]
