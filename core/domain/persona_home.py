"""The persona home folder's ``persona.yaml`` contract (plan 019 stage 1).

A person lives in git as one folder — ``persona.yaml`` (who they are, in numbers),
``card.md`` (who they are, in their own words) and ``voice.md`` (how they write).
This module is the validated shape of the yaml; reading the files is the job of
``ai/services/crowd/persona_homes.py`` (``core`` does no I/O and parses no YAML).

Every block after ``wallet`` is optional and defaults to "not set", because stage 1
only moves identity into folders: reflexes, schedules, sizes, attention, tools and
the social graph are filled in by the later stages and their arithmetic lives in
``core/crowd/``. An unset block is ``None`` — never a silently invented default.
"""
from __future__ import annotations

from typing import Literal, Optional

from pydantic import BaseModel, Field, field_validator, model_validator

Conviction = Literal["light", "normal", "heavy"]
CONVICTIONS: tuple[str, ...] = ("light", "normal", "heavy")


class DcaSchedule(BaseModel):
    """Buy on a schedule, whatever the tape says (stage 2)."""

    weekday: int = Field(ge=0, le=6, description="0 = Monday")
    usd: Optional[float] = Field(default=None, gt=0)
    pct_cash: Optional[float] = Field(default=None, gt=0, le=100)

    @model_validator(mode="after")
    def _one_amount(self) -> "DcaSchedule":
        if (self.usd is None) == (self.pct_cash is None):
            raise ValueError("a DCA schedule names exactly one of usd or pct_cash")
        return self


class RebalanceBand(BaseModel):
    """Trade back to a target BTC weight once the weight leaves the band (stage 2)."""

    target_btc_weight: float = Field(ge=0.0, le=1.0)
    band: float = Field(gt=0.0, le=0.5)


class Reflexes(BaseModel):
    """Standing orders evaluated in code before anyone is asked (stage 2)."""

    stop_loss_pct: Optional[float] = Field(default=None, gt=0, description="sell when unrealized P&L <= -x")
    stop_sell_pct: float = Field(default=100.0, gt=0, le=100)
    take_profit_pct: Optional[float] = Field(default=None, gt=0, description="sell when unrealized P&L >= x")
    take_profit_sell_pct: float = Field(default=50.0, gt=0, le=100)
    dca: Optional[DcaSchedule] = None
    rebalance: Optional[RebalanceBand] = None

    def is_empty(self) -> bool:
        return (
            self.stop_loss_pct is None and self.take_profit_pct is None
            and self.dca is None and self.rebalance is None
        )


class IncomeSchedule(BaseModel):
    """New cash on a schedule; disclosed as a deposit, never counted as flow (stage 2)."""

    usd: float = Field(gt=0)
    every: Literal["weekly", "monthly"]
    weekday: Optional[int] = Field(default=None, ge=0, le=6)
    day_of_month: Optional[int] = Field(default=None, ge=1, le=28)

    @model_validator(mode="after")
    def _day_matches_cadence(self) -> "IncomeSchedule":
        if self.every == "weekly" and self.weekday is None:
            raise ValueError("a weekly income names its weekday")
        if self.every == "monthly" and self.day_of_month is None:
            raise ValueError("a monthly income names its day_of_month")
        return self


class Sizes(BaseModel):
    """Conviction -> percent. BUY is % of cash, SELL is % of holdings (stage 3)."""

    buy: dict[str, float]
    sell: dict[str, float]

    @field_validator("buy", "sell")
    @classmethod
    def _three_levels(cls, value: dict[str, float]) -> dict[str, float]:
        if tuple(sorted(value)) != tuple(sorted(CONVICTIONS)):
            raise ValueError(f"sizes need exactly {CONVICTIONS}")
        for k in CONVICTIONS:
            if not 0 < value[k] <= 100:
                raise ValueError(f"size {k} must be in (0, 100]")
        if not value["light"] <= value["normal"] <= value["heavy"]:
            raise ValueError("sizes must not shrink with conviction")
        return value


class Attention(BaseModel):
    """Probability this person looks at the market today (stage 5)."""

    base: float = Field(ge=0.0, le=1.0)
    big_move: float = Field(ge=0.0, le=1.0)
    move_pct: float = Field(default=3.0, gt=0)


SearchProvider = Literal["tavily", "tinyfish", "keenable", "exa", "perplexity"]
SEARCH_PROVIDERS: tuple[str, ...] = ("tavily", "tinyfish", "keenable", "exa", "perplexity")
SEARCH_FALLBACK: tuple[str, ...] = ("tavily", "tinyfish", "keenable")


class WebSearchBudget(BaseModel):
    """``provider`` is the person's own search source (Treg stage 3, 2026-10-18). It is
    fixed per person, never drawn per call, so a source's effect on decisions stays
    measurable. Unset means Tavily, the source before the field existed."""

    per_day: int = Field(ge=0, le=5)
    topic: Literal["news", "general", "finance"] = "news"
    provider: SearchProvider = "tavily"

    def ladder(self) -> list[str]:
        """The person's provider first, then ``SEARCH_FALLBACK`` in order, without repeats."""
        return list(dict.fromkeys((self.provider, *SEARCH_FALLBACK)))


class Tools(BaseModel):
    """Read-only tools this person may call, with daily budgets (stage 4)."""

    web_search: Optional[WebSearchBudget] = None
    read_section: int = Field(default=0, ge=0, le=5)
    price_history: int = Field(default=0, ge=0, le=3)


class Social(BaseModel):
    """Who this person reads, talks to and sits with (stage 5)."""

    follows: list[str] = Field(default_factory=list)
    friends: dict[str, str] = Field(default_factory=dict)   # code -> one-line relationship
    groups: list[str] = Field(default_factory=list)


class Wallet(BaseModel):
    initial_cash_usd: float = Field(ge=0.0)
    initial_btc_fraction: float = Field(ge=0.0, le=1.0, default=0.0)


class PersonaSpec(BaseModel):
    """One ``persona.yaml``. Identity and numbers only; prose lives in the markdown files."""

    code: str = Field(min_length=3, max_length=16)
    archetype: str
    subtype: str
    model: str = Field(description="provider:model, e.g. openai:gpt-5-mini")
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
    home_path: str                      # "btc-v2/CAUT-04", relative to the personas root
    spec: PersonaSpec
    card: str = ""
    voice: str = ""
    card_hash: str = ""                 # sha256 of card.md, so a changed card is visible in the table


__all__ = [
    "Attention",
    "CONVICTIONS",
    "Conviction",
    "DcaSchedule",
    "IncomeSchedule",
    "PersonaHome",
    "PersonaSpec",
    "RebalanceBand",
    "Reflexes",
    "SEARCH_FALLBACK",
    "SEARCH_PROVIDERS",
    "SearchProvider",
    "Sizes",
    "Social",
    "Tools",
    "Wallet",
    "WebSearchBudget",
]
