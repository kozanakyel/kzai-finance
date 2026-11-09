"""The ``persona.yaml`` contract: everything one person's home folder says, validated.

A person lives in git as one folder: ``persona.yaml`` (who they are, in numbers),
``card.md`` (who they are, in their own words) and ``voice.md`` (how they write). This
is where the domains meet, so it lives in the crowd: the wallet and the rules come from
``app/finance``, the ties and attention from ``app/society``, the tools from
``app/people``. Reading the files is ``app/crowd/population.py``.
"""
from __future__ import annotations

from typing import Literal, Optional

from pydantic import BaseModel, Field, field_validator

from app.finance.rules import IncomeSchedule, Reflexes, Sizes
from app.people.life import LifeFacts
from app.people.models import Tools
from app.society.models import Attention, Social


class Wallet(BaseModel):
    initial_cash_usd: float = Field(ge=0.0)
    initial_asset_fraction: float = Field(ge=0.0, le=1.0, default=0.0)


class PersonaSpec(BaseModel):
    """One ``persona.yaml``. Identity and numbers only; prose lives in the markdown files."""

    code: str = Field(min_length=3, max_length=16)
    archetype: str
    subtype: str
    model: str = Field(description="provider:model, e.g. anthropic:claude-haiku-5-5")
    reasoning_effort: Optional[str] = None
    backstory: str = ""
    traits: dict[str, float | int | str] = Field(default_factory=dict)
    wallet: Wallet
    reads: dict[str, str] = Field(default_factory=dict)
    sees_whale_alert: bool = True
    sees_retail_chatter: bool = False
    reflexes: Optional[Reflexes] = None
    income: Optional[IncomeSchedule] = None
    sizes: Optional[Sizes] = None
    attention: Optional[Attention] = None
    round: Optional[Literal["A", "B"]] = None
    tools: Optional[Tools] = None
    social: Optional[Social] = None

    @field_validator("model")
    @classmethod
    def _provider_colon_model(cls, value: str) -> str:
        if ":" not in value:
            raise ValueError("model must be provider:model")
        return value

    @field_validator("reads")
    @classmethod
    def _depths(cls, value: dict[str, str]) -> dict[str, str]:
        bad = {k: v for k, v in value.items() if v not in ("full", "headlines")}
        if bad:
            raise ValueError(f"read depth must be full or headlines: {bad}")
        return value

    @property
    def model_provider(self) -> str:
        return self.model.split(":", 1)[0]

    @property
    def model_name(self) -> str:
        return self.model.split(":", 1)[1]


class PersonaHome(BaseModel):
    """A loaded folder: the spec plus the two prose files and where it came from."""

    population_id: str
    home_path: str                      # "crowd-v2/CAUT-04", relative to the personas root
    spec: PersonaSpec
    card: str = ""
    voice: str = ""
    card_hash: str = ""                 # sha256 of card.md, so a changed card is visible in the table
    life_story: str = ""                # story.md in full once a life is written; empty until then
    life_facts: str = ""                # every fact in life.yaml but the memories, as plain lines
    memories: list[str] = Field(default_factory=list)   # every memory in life.yaml, oldest first
    social_role: str = ""               # broadcaster | coach | regular | lurker | offline, from life.yaml
    life: Optional[LifeFacts] = None    # life.yaml parsed: the day plan and time zone wake-ups read


__all__ = ["PersonaHome", "PersonaSpec", "Wallet"]
