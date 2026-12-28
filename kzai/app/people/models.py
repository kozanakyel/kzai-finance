"""One person: who they are, what they may use, what they decide and what their day was.

A person is identity plus the wallet they started with; everything they do with money
goes through ``app/finance``. A person is not tied to a coin: the same person can hold
a wallet per symbol, and the symbol belongs to the run.
"""
from __future__ import annotations

from datetime import date, datetime
from enum import Enum
from typing import Literal, Optional
from uuid import UUID, uuid4

from pydantic import BaseModel, Field

from app.finance.models import Order, OrderIntent, StandingOrder, WalletState


class Person(BaseModel):
    """Who someone is, which model speaks for them and where their home folder is."""

    population_id: str
    persona_code: str            # "FOMO-03", "WHALE-01"
    model_provider: str          # "openai" | "anthropic" ("groq" in historical rows)
    model: str
    reasoning_effort: Optional[str] = None
    traits: dict = Field(default_factory=dict)
    created_at: datetime = Field(default_factory=datetime.utcnow)
    # The home folder. None for a population minted before folders existed.
    subtype: Optional[str] = None
    home_path: Optional[str] = None
    card_hash: Optional[str] = None

    @property
    def model_key(self) -> str:
        return f"{self.model_provider}:{self.model}"


class ReadDepth(str, Enum):
    FULL = "full"
    HEADLINES = "headlines"


class Persona(Person):
    """A person in the crowd: their archetype, what they read and their opening wallet."""

    archetype: str               # FinancialPersonalityType.value
    # section -> "full" | "headlines". Sections absent here are not seen at all.
    reads: dict[str, str] = Field(default_factory=dict)
    sees_whale_alert: bool = True
    sees_retail_chatter: bool = False
    initial_cash_usd: float = Field(ge=0.0)
    initial_asset_fraction: float = Field(ge=0.0, le=1.0, default=0.0)


class Evidence(BaseModel):
    """One checkable item behind a decision: a verbatim quote from a page or post the
    person was shown, or a number from a named input field."""

    source: str
    quote: Optional[str] = None
    value: Optional[float | int | str] = None


class DirectMessage(BaseModel):
    to: str
    text: str


READS: tuple[str, ...] = ("bullish", "bearish", "unclear")
JUDGEMENT_TRIGGER = "judgement"      # persona_days.trigger for a judgement decision
# What the stored ``prompt_version`` of a person's day says about the texts behind it: "018" the checklist,
# "019" the judgement stack until 2026-12-23, "020" since then (spot only, true stop status, no score of
# one's calls, a softer question about tomorrow, 49 ready-made trade orders out of the lives).
JUDGEMENT_VERSION = "020"
JUDGEMENT_VERSIONS: tuple[str, ...] = ("019", JUDGEMENT_VERSION)


class FollowChange(BaseModel):
    """Someone a person starts or stops following, in their own words. Words, never money;
    the code decides whether the change is allowed (see ``app/society/network.py``)."""

    code: str
    why: str = ""


class PersonaDecision(OrderIntent):
    """What the person answered, validated. ``is_fallback`` marks a failed call.

    ``order_source`` says whether a model decided ("decision"), a standing order
    ("reflex": stop, target, rebalance) or a schedule ("schedule": DCA) placed the day's
    order with no call at all. ``outlook_tomorrow`` / ``outlook_week`` are what the person
    expects next (up, down, flat, unsure, for tomorrow also not_my_horizon; ``app/people/outlook.py``), ``read_note`` why,
    ``outlook_change`` what would change their mind and ``plan`` what they mean to do tomorrow;
    ``read`` is derived from the tomorrow answer (bullish, bearish, unclear), whatever their
    wallet allows. ``conviction`` picked ``size_pct`` from their own table; ``evidence``
    is what the validator checked (``grounding_ok``). ``standing_orders``, ``post`` and
    ``dms`` are standing instructions and words, never money.
    """

    is_fallback: bool = False
    fallback_reason: str = ""
    read: Optional[str] = None
    read_note: str = ""
    outlook_tomorrow: Optional[str] = None
    outlook_week: Optional[str] = None
    outlook_change: str = ""
    plan: str = ""
    conviction: Optional[str] = None
    evidence: list[Evidence] = Field(default_factory=list)
    grounding_ok: Optional[bool] = None
    standing_orders: list[StandingOrder] = Field(default_factory=list)
    post: Optional[str] = None
    dms: list[DirectMessage] = Field(default_factory=list)
    prompt_version: str = "018"       # "018" checklist · JUDGEMENT_VERSIONS judgement stack
    asleep: bool = False              # did not look today: HOLD, no call, empty input_hash
    answered_by: str = ""             # "provider:model" when the backup answered, not their own model
    follow: Optional[FollowChange] = None     # someone I start reading from tomorrow
    unfollow: Optional[FollowChange] = None   # someone I stop reading from tomorrow
    # Did they open today's paper (``app/crowd/paper.py``)? A Jev draw at the close for people with a
    # written life; None = not drawn (no life, no paper, asleep, a standing order). ``paper_opened_p``
    # is Jev's probability of "yes", None when Jev did not answer and the paper stayed open.
    paper_opened: Optional[bool] = None
    paper_opened_p: Optional[float] = None
    # How likely they think the coin is higher a week from tonight (0-100), when they said it.
    # A record of their belief only; it moves no money.
    chance_up_week: Optional[float] = None


class PersonaDayRecord(BaseModel):
    """One person on one run day: wallet before, what they saw, what they did, wallet after."""

    id: UUID = Field(default_factory=uuid4)
    run_id: UUID
    population_id: str
    persona_code: str
    symbol: str
    simulation_date: date
    archetype: str
    model: str
    state_before: WalletState
    input_hash: str = ""
    decision: PersonaDecision
    order: Order
    state_after: WalletState
    latency_s: float = 0.0
    tokens_in: int = 0
    tokens_out: int = 0
    cost_usd: float = 0.0
    deposit_usd: float = 0.0            # cash that arrived today, before the order
    n_tool_calls: int = 0               # read-only tool calls made while deciding
    round: Optional[str] = None         # "A" (early movers) | "B" | None (reflex, asleep, checklist)


class PersonaStopView(BaseModel):
    """What a person thought on a night their stop sold for them, asked after the day was
    stored. Append-only in ``persona_stop_views``. ``decision`` has the shape of any other
    night's answer and is an opinion only: it never becomes an order, a journal line, a
    message or a standing order (``app/crowd/stop_views.py``)."""

    id: UUID = Field(default_factory=uuid4)
    run_id: UUID
    population_id: str
    persona_code: str
    symbol: str
    simulation_date: date
    archetype: str
    model: str
    rule: str                            # the rule that sold for them
    would_have_looked: bool              # the attention draw they would have had without the stop
    wallet: WalletState                  # before the sale, as they were shown it
    decision: PersonaDecision
    tool_calls: list[dict] = Field(default_factory=list)
    input_hash: str = ""
    latency_s: float = 0.0
    tokens_in: int = 0
    tokens_out: int = 0
    cost_usd: float = 0.0                # not part of the run's own cost
    created_at: datetime = Field(default_factory=datetime.utcnow)


class PersonMemory(BaseModel):
    """What a person remembers of a stretch of their own life, in their own words: a week
    (written on the Sunday) or a month (written on its last day). Append-only in
    ``person_memories``; nothing is deleted. The last eight weeks and every month enter
    the prompt; older days open through the notebook tool."""

    id: UUID = Field(default_factory=uuid4)
    run_id: Optional[UUID] = None
    population_id: str = ""
    persona_code: str = ""
    symbol: str = ""
    kind: Literal["week", "month"]
    period_start: date
    period_end: date
    text: str
    created_at: datetime = Field(default_factory=datetime.utcnow)


class PersonaBelief(BaseModel):
    """One sentence a person wrote about their own trading on a Sunday reflection, with the
    ``my_experience`` fact it was written from. Append-only in ``persona_beliefs``; the
    newest reflection date is the person's current beliefs. Words: they enter the prompt
    stack and never the ledger."""

    id: UUID = Field(default_factory=uuid4)
    run_id: Optional[UUID] = None
    population_id: str = ""
    persona_code: str = ""
    symbol: str = ""
    simulation_date: Optional[date] = None
    text: str
    from_fact: str
    note: Optional[str] = None
    created_at: datetime = Field(default_factory=datetime.utcnow)


# "x" searches posts on X (TikHub, then AnyAPI, through Treg): what people are saying, not articles.
SearchProvider = Literal["tavily", "tinyfish", "keenable", "exa", "perplexity", "x"]
SEARCH_PROVIDERS: tuple[str, ...] = ("tavily", "tinyfish", "keenable", "exa", "perplexity", "x")
SEARCH_FALLBACK: tuple[str, ...] = ("tavily", "tinyfish", "keenable")


class WebSearchBudget(BaseModel):
    """``provider`` is the person's own search source. It is fixed per person, never drawn
    per call, so a source's effect on decisions stays measurable. Unset means Tavily."""

    per_day: int = Field(ge=0)
    topic: Literal["news", "general", "finance"] = "news"
    provider: SearchProvider = "tavily"

    def ladder(self) -> list[str]:
        """The person's provider first, then ``SEARCH_FALLBACK`` in order, without repeats."""
        return list(dict.fromkeys((self.provider, *SEARCH_FALLBACK)))


class Tools(BaseModel):
    """Read-only tools this person may call, with daily budgets."""

    web_search: Optional[WebSearchBudget] = None
    read_section: int = Field(default=0, ge=0)
    price_history: int = Field(default=0, ge=0)


class PersonaToolCall(BaseModel):
    """One read-only tool call a person made while deciding. Append-only; a replay re-reads
    ``result`` for ``web_search`` and never searches again."""

    id: UUID = Field(default_factory=uuid4)
    run_id: Optional[UUID] = None
    population_id: str = ""
    persona_code: str = ""
    symbol: str = ""
    simulation_date: Optional[date] = None
    called_at: datetime = Field(default_factory=datetime.utcnow)
    tool: str
    arguments: dict = Field(default_factory=dict)
    result: str
    ok: bool = True
    n_results: int = 0
    n_dropped_after_close: int = 0
    cost_usd: float = 0.0
    provider: Optional[str] = None   # web_search: the source whose results were shown


__all__ = [
    "DirectMessage", "Evidence", "FollowChange", "JUDGEMENT_TRIGGER", "Person", "Persona", "PersonMemory", "PersonaBelief",
    "PersonaDayRecord", "PersonaDecision", "PersonaStopView", "PersonaToolCall", "READS", "ReadDepth",
    "SEARCH_FALLBACK", "SEARCH_PROVIDERS", "SearchProvider", "Tools", "WebSearchBudget",
]
