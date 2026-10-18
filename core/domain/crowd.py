"""Domain models for the ledgered crowd (plan 015).

A *persona* is one named person in a simulated market population. Unlike the six
archetype cohorts of the original chain, a persona carries money forward: cash, BTC,
an average entry, a P&L, a mood. The language model only ever returns an *order*;
everything after the order is arithmetic in ``core/crowd/ledger.py``.

``core`` may not import ``ai`` or ``infra``, so every model here is plain pydantic and
the archetype behaviour that the ledger needs (size caps, forced-flow rules) travels
as an ``ArchetypeSpec`` value object instead of being looked up.
"""
from __future__ import annotations

from datetime import date, datetime
from enum import Enum
from typing import Optional
from uuid import UUID, uuid4

from pydantic import BaseModel, Field


class OrderSide(str, Enum):
    BUY = "BUY"
    SELL = "SELL"
    HOLD = "HOLD"


class ReadDepth(str, Enum):
    FULL = "full"
    HEADLINES = "headlines"


class ArchetypeSpec(BaseModel):
    """The part of an archetype the *ledger* needs — never the prompt text.

    ``max_buy_pct_cash`` / ``max_sell_pct_holdings`` cap what an order may move in
    one day regardless of what the model asked for. ``forced_sell_pct`` and
    ``chase_pct`` drive the computed payoff matrix: the share of holdings a member
    dumps when a shock pushes them past their loss tolerance, and the share of cash
    a member chases with when a shock runs away from them.
    """

    archetype: str
    max_buy_pct_cash: float = Field(ge=0.0, le=100.0)
    max_sell_pct_holdings: float = Field(ge=0.0, le=100.0)
    forced_sell_pct: float = Field(ge=0.0, le=100.0, default=0.0)
    chase_pct: float = Field(ge=0.0, le=100.0, default=0.0)


class Persona(BaseModel):
    """One person in the population. Generated once, persisted, reused every day."""

    population_id: str
    persona_code: str            # "FOMO-03", "WHALE-01"
    symbol: str
    archetype: str               # FinancialPersonalityType.value
    model_provider: str          # "openai" | "anthropic" ("groq" in historical rows)
    model: str
    reasoning_effort: Optional[str] = None
    traits: dict = Field(default_factory=dict)
    # section -> "full" | "headlines". Sections absent here are not seen at all.
    reads: dict[str, str] = Field(default_factory=dict)
    sees_whale_alert: bool = True
    sees_retail_chatter: bool = False
    initial_cash_usd: float = Field(ge=0.0)
    initial_btc_fraction: float = Field(ge=0.0, le=1.0, default=0.0)
    created_at: datetime = Field(default_factory=datetime.utcnow)
    # Plan 019 stage 1: the person's home folder. None for a population minted from
    # the RNG stream before folders existed; the folder is the source once synced.
    subtype: Optional[str] = None
    home_path: Optional[str] = None
    card_hash: Optional[str] = None

    @property
    def model_key(self) -> str:
        return f"{self.model_provider}:{self.model}"


class StandingOrder(BaseModel):
    """A stop or a profit target a person asked to keep running (plan 019).

    ``pct`` is the unrealized P&L level that fires it (negative for a stop, positive
    for a target); ``sell_pct`` is the share of holdings sold when it does. It is
    evaluated in ``core/crowd/reflexes.py`` before anyone is asked, so a person who
    does not look today is still stopped out.
    """

    kind: str = Field(pattern="^(stop|target)$")
    pct: float
    sell_pct: float = Field(gt=0.0, le=100.0, default=100.0)


class PersonaState(BaseModel):
    """A wallet plus the behavioural state the ledger derives from it.

    Nullable fields are null when unmeasured: ``avg_entry`` and
    ``unrealized_pnl_pct`` are null while the person holds nothing.
    """

    cash_usd: float = Field(ge=0.0)
    btc_units: float = Field(ge=0.0)
    avg_entry: Optional[float] = None
    unrealized_pnl_pct: Optional[float] = None
    realized_pnl_usd: float = 0.0
    equity_usd: float = 0.0
    peak_equity_usd: float = 0.0
    drawdown_pct: float = 0.0
    days_in_position: int = 0
    losing_streak: int = 0
    regret_flag: bool = False
    last_sale_price: Optional[float] = None
    last_sale_date: Optional[date] = None
    mood: str = "neutral"
    last_actions: list[str] = Field(default_factory=list)   # newest last, max 3
    journal: list[str] = Field(default_factory=list)        # newest last, max 5
    # Plan 019 stage 2: new cash that arrived on a schedule, cumulative. It is never
    # flow and never P&L — the evaluator subtracts it before scoring a wallet.
    deposits_total_usd: float = Field(ge=0.0, default=0.0)
    # Stops and targets the person asked for (stage 3); they override the yaml defaults.
    standing_orders: list[StandingOrder] = Field(default_factory=list)
    # Exits that fired and have not re-armed: a stop or target fires once per crossing,
    # never day after day on the coins it left behind.
    disarmed_reflexes: list[str] = Field(default_factory=list)
    # Plan 019 stage 5: quiet days since the last filled order; past patience_days the
    # person is bored, looks more often and is told so.
    days_since_trade: int = 0


# Where a persona day's order came from (plan 019 stage 2).
ORDER_SOURCES: tuple[str, ...] = ("decision", "reflex", "schedule", "asleep")
READS: tuple[str, ...] = ("bullish", "bearish", "unclear")
CONVICTIONS: tuple[str, ...] = ("light", "normal", "heavy")
JUDGEMENT_TRIGGER = "judgement"      # persona_days.trigger for a stage 3 decision


class Evidence(BaseModel):
    """One checkable item behind a decision (plan 019 stage 3): a verbatim quote from a
    page or post the person was shown, or a number from a named input field."""

    source: str
    quote: Optional[str] = None
    value: Optional[float | int | str] = None


class DirectMessage(BaseModel):
    to: str
    text: str = Field(max_length=280)


class PersonaDecision(BaseModel):
    """What the model answered, validated. ``is_fallback`` marks a failed call.

    Plan 019 stage 2: ``order_source`` says whether a model decided ("decision") or
    a standing order ("reflex": stop, target, rebalance) or a schedule ("schedule":
    DCA) placed the day's order with no call at all. Old rows default to "decision".

    Plan 019 stage 3 (judgement): ``read`` is the person's opinion on the day whatever
    their wallet allows; ``conviction`` picked ``size_pct`` from their own table;
    ``evidence`` is what the validator checked (``grounding_ok``); ``standing_orders``,
    ``post`` and ``dms`` are words and standing instructions, never money. A checklist
    decision (plans 015–018) leaves them at their defaults, so old rows still load.
    """

    trigger: str = "none"
    action: OrderSide = OrderSide.HOLD
    size_pct: float = Field(ge=0.0, le=100.0, default=0.0)
    confidence: float = Field(ge=0.0, le=1.0, default=0.0)
    journal: str = ""
    is_fallback: bool = False
    fallback_reason: str = ""
    order_source: str = "decision"
    read: Optional[str] = None
    read_note: str = ""
    conviction: Optional[str] = None
    evidence: list[Evidence] = Field(default_factory=list)
    grounding_ok: Optional[bool] = None
    standing_orders: list[StandingOrder] = Field(default_factory=list)
    post: Optional[str] = None
    dms: list[DirectMessage] = Field(default_factory=list)
    prompt_version: str = "018"       # "018" checklist · "019" judgement stack
    asleep: bool = False              # stage 5: did not look today; HOLD, no call, empty input_hash


class PersonaOrder(BaseModel):
    """The executed order after caps. Signed: positive = the person bought."""

    side: OrderSide
    usd: float = 0.0      # +bought, -sold (notional at price)
    btc: float = 0.0      # +bought, -sold
    price: float
    requested_pct: float = 0.0
    executed_pct: float = 0.0
    capped: bool = False
    fee_usd: float = 0.0


class PersonaDayRecord(BaseModel):
    """One persona on one run day: state before, what it saw, what it did, state after."""

    id: UUID = Field(default_factory=uuid4)
    run_id: UUID
    population_id: str
    persona_code: str
    symbol: str
    simulation_date: date
    archetype: str
    model: str
    state_before: PersonaState
    input_hash: str = ""
    decision: PersonaDecision
    order: PersonaOrder
    state_after: PersonaState
    latency_s: float = 0.0
    tokens_in: int = 0
    tokens_out: int = 0
    cost_usd: float = 0.0
    deposit_usd: float = 0.0            # plan 019 stage 2: cash that arrived today, before the order
    n_tool_calls: int = 0               # plan 019 stage 4: read-only tool calls made while deciding
    round: Optional[str] = None         # plan 019 stage 5: "A" (early movers) | "B" | None (reflex, asleep, checklist)


class PersonaToolCall(BaseModel):
    """One read-only tool call a person made while deciding (plan 019 stage 4). Append-only;
    a replay re-reads ``result`` for ``web_search`` and never searches again."""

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
    provider: Optional[str] = None   # web_search: the source whose results were shown (Treg stage 3)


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


class MarketMakerBook(BaseModel):
    """The computed liquidity provider: it takes the other side of net crowd flow."""

    inventory_btc: float = 0.0
    cash_usd: float = 0.0
    equity_usd: float = 0.0
    fee_income_usd: float = 0.0


class ForcedFlow(BaseModel):
    """Payoff matrix cell: what the crowd's own rules would force at a price shock."""

    shock_pct: float
    forced_sell_usd: float = 0.0
    forced_buy_usd: float = 0.0
    n_forced_sellers: int = 0
    n_forced_buyers: int = 0


class CrowdRunRecord(BaseModel):
    """One crowd run (one population, one symbol, one day). Append-only."""

    run_id: UUID = Field(default_factory=uuid4)
    population_id: str
    symbol: str
    simulation_date: date
    generated_at: datetime = Field(default_factory=datetime.utcnow)
    mode: str = "live"                # "live" | "replay"
    close: float

    n_personas: int = 0
    n_called: int = 0
    n_fallback: int = 0
    n_reflex_orders: int = 0            # plan 019 stage 2: orders placed by a reflex or a schedule
    deposits_usd: float = 0.0           # plan 019 stage 2: new cash today, disclosed, never counted as flow

    buy_usd: float = 0.0
    sell_usd: float = 0.0
    net_flow_usd: float = 0.0
    gross_flow_usd: float = 0.0
    crowd_equity_usd: float = 0.0
    flow_ratio: float = 0.0            # net_flow_usd / crowd_equity_usd
    activity_ratio: float = 0.0        # gross_flow_usd / crowd_equity_usd

    heads_buy: int = 0
    heads_sell: int = 0
    heads_hold: int = 0
    heads_asleep: int = 0               # plan 019 stage 5: held because they did not look (a subset of heads_hold)
    headcount_herding: Optional[float] = None    # (buyers - sellers) / N
    capital_herding: Optional[float] = None      # (buy_usd - sell_usd) / gross
    crowd_implied_move_pct: Optional[float] = None

    verdict: str = "neutral"
    verdict_margin: float = 0.0
    # Plan 019 stage 3: what the awake people think, beside what their money did.
    # Equity-weighted (bullish − bearish) / equity of everyone with a read; None when
    # nobody gave one. pent_up_buy_usd is the equity of people who read bullish and
    # cannot buy (all-in), pent_up_sell_usd the cash of bears who hold no coins.
    # Reported, never counted as flow: the verdict stays verdict_from_flow.
    belief_balance: Optional[float] = None
    pent_up_buy_usd: Optional[float] = None
    pent_up_sell_usd: Optional[float] = None

    market_maker: MarketMakerBook = Field(default_factory=MarketMakerBook)
    forced_flows: list[ForcedFlow] = Field(default_factory=list)
    trap_side: str = "none"            # "longs_exposed" | "shorts_exposed" | "none"

    cost_usd: float = 0.0
    warnings: list[str] = Field(default_factory=list)
    payload: dict = Field(default_factory=dict)


class PersonaRuleAudit(BaseModel):
    """One decision checked against the checklist the prompt gave (plan 019 stage 0).

    ``rule_*`` is the checklist's answer with every text condition read as false;
    ``alt_*`` is set only when reading the text conditions as true changes it.
    ``match`` is None for a fallback: the model never answered, so there is nothing
    to compare.
    """

    persona_code: str
    archetype: str
    model: str = ""
    is_fallback: bool = False
    order_source: str = "decision"      # a reflex / schedule row has no model answer to compare
    llm_trigger: str = "none"
    llm_action: OrderSide = OrderSide.HOLD
    rule_trigger: str = "none"
    rule_action: OrderSide = OrderSide.HOLD
    alt_trigger: Optional[str] = None
    alt_action: Optional[OrderSide] = None
    match: Optional[bool] = None
    can_buy: bool = False
    can_sell: bool = False


class CrowdRunAudit(BaseModel):
    """How much of one run a fixed rule table reproduces, and who could trade at all.

    Derived and deterministic: recomputing it from the same run gives the same row,
    so unlike ``crowd_runs`` it may be upserted. ``match_share`` is None when no
    decision was evaluated; ``cash_share`` is None when the crowd has no equity.
    """

    run_id: UUID
    population_id: str
    symbol: str
    simulation_date: date
    rule_version: str
    computed_at: datetime = Field(default_factory=datetime.utcnow)
    n_people: int = 0                  # everyone in the run, fallbacks included
    n_evaluated: int = 0
    n_match: int = 0
    match_share: Optional[float] = None
    n_judgement: int = 0
    n_rule_trades: int = 0
    n_llm_trades: int = 0
    n_can_buy: int = 0
    n_can_sell: int = 0
    cash_share: Optional[float] = None
    items: list[PersonaRuleAudit] = Field(default_factory=list)

    def summary(self) -> str:
        """One line for the mail and the API, so both say the same."""
        n = self.n_people
        if self.match_share is None:
            return f"rule check: no decision evaluated · checklist {self.rule_version}"
        cash = f"{self.cash_share:.0%}" if self.cash_share is not None else "n/a"
        return (
            f"rule table reproduces {self.n_match}/{self.n_evaluated} decisions ({self.match_share:.0%}) · "
            f"checklist {self.rule_version} · could buy {self.n_can_buy}/{n} · "
            f"could sell {self.n_can_sell}/{n} · cash {cash} of equity"
        )
