"""Population configuration for the ledgered crowd (plan 015).

What lives here: how many people each archetype gets, how much money, which pages
they read and how deeply, what the ledger caps them at, what the payoff matrix
assumes they do under a shock, which models the pool contains, and what a call
costs. What does NOT live here: prompt text (``ai/prompts/simulation/persona_prompts.py``)
and the arithmetic (``core/crowd``).

The six archetype shares come from ``DEFAULT_PERSONALITY_PROFILES`` and are not
restated; head counts are derived from ``population_share`` at build time.
"""
from __future__ import annotations

from pydantic import BaseModel, Field

from ai.config.simulation_config import DEFAULT_PERSONALITY_PROFILES
from ai.schemas.simulation.personality import FinancialPersonalityType
from core.domain.crowd import ArchetypeSpec

# Notional size of the whole simulated crowd. Every wallet is a share of this.
TOTAL_CROWD_CAPITAL_USD = 10_000_000.0

# Head count of the whole population; per-archetype counts follow population_share.
DEFAULT_POPULATION_SIZE = 36

# Round-robin order of the model pool. Personas are assigned so that every
# archetype has members on at least two models; the whale is pinned to the first.
MODEL_POOL_ORDER: tuple[str, ...] = (
    "openai:gpt-5-mini",
    "openai:gpt-5-nano",
    "groq:openai/gpt-oss-120b",
    "groq:openai/gpt-oss-20b",
)

# USD per million tokens (input, output), measured 2026-09-17 from the vendors'
# pricing pages. Used only to stamp an estimated cost on each stored call.
MODEL_PRICES_PER_M: dict[str, tuple[float, float]] = {
    "openai:gpt-5-mini": (0.25, 2.00),
    "openai:gpt-5-nano": (0.05, 0.40),
    "groq:openai/gpt-oss-120b": (0.15, 0.60),
    "groq:openai/gpt-oss-20b": (0.075, 0.30),
}


class ArchetypeTemplate(BaseModel):
    """Everything the population builder needs to mint people of one archetype."""

    archetype: str
    code_prefix: str
    spec: ArchetypeSpec
    # Sections this archetype can see and the probability a given member reads
    # the section in full rather than headlines only.
    sections: dict[str, float]
    # Optional sections a member may or may not subscribe to (probability).
    optional_sections: dict[str, float] = Field(default_factory=dict)
    initial_btc_fraction: tuple[float, float]       # uniform range
    loss_tolerance_pct: tuple[float, float]         # uniform range
    patience_days: tuple[int, int]
    leverage: tuple[float, float]
    # Per-person trigger thresholds (plan 018): trait -> uniform range. Each member
    # draws their own, so a cohort stops firing as one on the same number.
    trigger_traits: dict[str, tuple[float, float]] = Field(default_factory=dict)
    wealth_sigma: float                             # lognormal dispersion inside the cohort
    sees_whale_alert: bool = True
    sees_retail_chatter: bool = False
    backstories: tuple[str, ...]


ARCHETYPE_TEMPLATES: dict[str, ArchetypeTemplate] = {
    FinancialPersonalityType.FOMO_TRADER.value: ArchetypeTemplate(
        archetype=FinancialPersonalityType.FOMO_TRADER.value,
        code_prefix="FOMO",
        spec=ArchetypeSpec(
            archetype=FinancialPersonalityType.FOMO_TRADER.value,
            max_buy_pct_cash=90.0, max_sell_pct_holdings=100.0,
            forced_sell_pct=80.0, chase_pct=40.0,
        ),
        sections={"social_pulse": 0.9, "market_analysis": 0.4},
        optional_sections={"technical_trading": 0.3},
        initial_btc_fraction=(0.0, 0.4),
        loss_tolerance_pct=(3.0, 8.0),
        patience_days=(1, 3),
        leverage=(1.0, 3.0),
        trigger_traits={
            "chase_sentiment": (0.3, 0.7),      # trader mood this person needs to chase
            "chase_min_move_pct": (0.0, 1.5),   # ...and today's move must beat this
            "take_profit_pct": (3.0, 10.0),     # locks gains in on a stalling day
            "max_buy_pct": (40.0, 90.0),        # own cap on one buy; the ledger enforces it
        },
        wealth_sigma=0.6,
        sees_retail_chatter=True,
        backstories=(
            "27, junior developer, trades on a phone between meetings.",
            "34, runs a small e-commerce shop, discovered crypto in the last bull run.",
            "22, student, follows three influencers and a Telegram group.",
            "41, sales manager, got in after a colleague doubled his money.",
            "30, nurse, checks the chart on every break.",
            "25, gig driver, treats the app like a game.",
            "38, marketing lead, hates missing what everyone is talking about.",
            "29, barista, small account, big screenshots.",
            "45, accountant by day, momentum chaser by night.",
        ),
    ),
    FinancialPersonalityType.METHODICAL_INVESTOR.value: ArchetypeTemplate(
        archetype=FinancialPersonalityType.METHODICAL_INVESTOR.value,
        code_prefix="METH",
        spec=ArchetypeSpec(
            archetype=FinancialPersonalityType.METHODICAL_INVESTOR.value,
            max_buy_pct_cash=15.0, max_sell_pct_holdings=40.0,
            forced_sell_pct=0.0, chase_pct=0.0,
        ),
        sections={"macro_economic": 0.9, "technical_trading": 0.7, "market_analysis": 0.6},
        optional_sections={"regulatory_political": 0.5},
        initial_btc_fraction=(0.4, 0.75),
        loss_tolerance_pct=(15.0, 30.0),
        patience_days=(7, 30),
        leverage=(1.0, 1.0),
        wealth_sigma=0.7,
        backstories=(
            "44, engineer, invests a fixed amount monthly and hates being rushed.",
            "52, pension-minded dentist, reads the macro column before breakfast.",
            "37, data analyst, keeps a spreadsheet of every entry.",
            "49, small-business owner, buys weakness and nothing else.",
            "33, product manager, thesis-driven and slow.",
            "58, retired teacher, trims into strength, adds into fear.",
            "40, actuary, treats volatility as a discount, not a threat.",
        ),
    ),
    FinancialPersonalityType.WHALE_ACCUMULATOR.value: ArchetypeTemplate(
        archetype=FinancialPersonalityType.WHALE_ACCUMULATOR.value,
        code_prefix="WHALE",
        spec=ArchetypeSpec(
            archetype=FinancialPersonalityType.WHALE_ACCUMULATOR.value,
            max_buy_pct_cash=25.0, max_sell_pct_holdings=15.0,
            forced_sell_pct=0.0, chase_pct=0.0,
        ),
        sections={"macro_economic": 1.0, "regulatory_political": 1.0, "market_analysis": 0.5},
        optional_sections={"technical_trading": 0.5, "geopolitical_global": 0.5},
        initial_btc_fraction=(0.55, 0.75),
        loss_tolerance_pct=(25.0, 40.0),
        patience_days=(30, 120),
        leverage=(1.0, 1.0),
        wealth_sigma=0.3,
        sees_whale_alert=False,
        sees_retail_chatter=True,
        backstories=(
            "Family office desk, thinks in quarters, accumulates into other people's fear.",
            "Early holder turned treasury manager, distributes into euphoria in tranches.",
        ),
    ),
    FinancialPersonalityType.CAUTIOUS_INVESTOR.value: ArchetypeTemplate(
        archetype=FinancialPersonalityType.CAUTIOUS_INVESTOR.value,
        code_prefix="CAUT",
        spec=ArchetypeSpec(
            archetype=FinancialPersonalityType.CAUTIOUS_INVESTOR.value,
            max_buy_pct_cash=10.0, max_sell_pct_holdings=25.0,
            forced_sell_pct=25.0, chase_pct=0.0,
        ),
        sections={"regulatory_political": 0.8, "macro_economic": 0.8, "geopolitical_global": 0.6},
        optional_sections={"market_analysis": 0.3},
        initial_btc_fraction=(0.2, 0.5),
        loss_tolerance_pct=(6.0, 12.0),
        patience_days=(5, 20),
        leverage=(1.0, 1.0),
        wealth_sigma=0.6,
        backstories=(
            "55, civil servant, would rather miss the move than take the drawdown.",
            "36, two kids, only invests what she can forget about.",
            "63, semi-retired, reads the regulatory column for danger first.",
            "42, teacher, keeps most of it in cash and feels fine about it.",
            "31, junior doctor, avoids anything that moves 5% in a day.",
            "48, HR director, ambiguity makes her sit still.",
            "39, architect, adds a little only when the macro reads calm.",
            "57, farmer, distrusts hype on principle.",
            "34, translator, loss hurts twice as much as gain feels good.",
            "50, logistics manager, treats geopolitical alarms as a sell signal.",
            "28, paralegal, cautious by temperament and by budget.",
        ),
    ),
    FinancialPersonalityType.SPECULATOR.value: ArchetypeTemplate(
        archetype=FinancialPersonalityType.SPECULATOR.value,
        code_prefix="SPEC",
        spec=ArchetypeSpec(
            archetype=FinancialPersonalityType.SPECULATOR.value,
            max_buy_pct_cash=80.0, max_sell_pct_holdings=100.0,
            forced_sell_pct=100.0, chase_pct=50.0,
        ),
        sections={"technical_trading": 1.0, "market_analysis": 0.6},
        optional_sections={"social_pulse": 0.3},
        initial_btc_fraction=(0.0, 0.3),
        loss_tolerance_pct=(2.0, 5.0),
        patience_days=(1, 2),
        leverage=(2.0, 5.0),
        wealth_sigma=0.8,
        backstories=(
            "26, full-time chart trader, leverage is a tool not a sin.",
            "35, ex-poker player, binary conviction, tight stops.",
            "31, quant-curious engineer, trades breakouts and nothing else.",
            "29, prop-firm washout, presses levels when they clear.",
            "44, day trader since 2017, anchors on prior highs.",
        ),
    ),
    FinancialPersonalityType.PANIC_SELLER.value: ArchetypeTemplate(
        archetype=FinancialPersonalityType.PANIC_SELLER.value,
        code_prefix="PANIC",
        spec=ArchetypeSpec(
            archetype=FinancialPersonalityType.PANIC_SELLER.value,
            max_buy_pct_cash=50.0, max_sell_pct_holdings=100.0,
            forced_sell_pct=100.0, chase_pct=25.0,
        ),
        sections={"social_pulse": 0.9, "regulatory_political": 0.6, "geopolitical_global": 0.6},
        optional_sections={},
        initial_btc_fraction=(0.2, 0.5),
        loss_tolerance_pct=(2.0, 5.0),
        patience_days=(1, 2),
        leverage=(1.0, 1.0),
        wealth_sigma=0.5,
        sees_retail_chatter=True,
        backstories=(
            "47, first crypto position bought near a top, sells on every red candle.",
            "23, follows a doom account, one scary headline is enough.",
            "39, bought because a cousin did, re-enters after the bounce.",
        ),
    ),
}

ARCHETYPE_SPECS: dict[str, ArchetypeSpec] = {k: t.spec for k, t in ARCHETYPE_TEMPLATES.items()}

# Every per-person threshold any archetype may carry; the payload copies the ones a
# person has into their `me` block (plan 018).
TRIGGER_TRAIT_KEYS: tuple[str, ...] = tuple(
    dict.fromkeys(k for t in ARCHETYPE_TEMPLATES.values() for k in t.trigger_traits)
)

# Retail archetypes whose yesterday actions are visible as chatter to social readers.
RETAIL_ARCHETYPES: tuple[str, ...] = (
    FinancialPersonalityType.FOMO_TRADER.value,
    FinancialPersonalityType.SPECULATOR.value,
    FinancialPersonalityType.PANIC_SELLER.value,
    FinancialPersonalityType.CAUTIOUS_INVESTOR.value,
)


def head_counts(population_size: int = DEFAULT_POPULATION_SIZE) -> dict[str, int]:
    """Population share -> integer head count; at least one per archetype; sums to size."""
    shares = {p.type.value: p.population_share for p in DEFAULT_PERSONALITY_PROFILES}
    raw = {k: max(1, round(v * population_size)) for k, v in shares.items()}
    # Fix rounding drift on the largest cohort so the total is exact.
    drift = population_size - sum(raw.values())
    if drift:
        largest = max(raw, key=lambda k: shares[k])
        raw[largest] += drift
    return raw


def cohort_capital(total_usd: float = TOTAL_CROWD_CAPITAL_USD) -> dict[str, float]:
    return {p.type.value: p.capital_share * total_usd for p in DEFAULT_PERSONALITY_PROFILES}


def estimate_cost_usd(model_key: str, tokens_in: int, tokens_out: int) -> float:
    price = MODEL_PRICES_PER_M.get(model_key)
    if price is None:
        return 0.0
    return round((tokens_in * price[0] + tokens_out * price[1]) / 1_000_000.0, 6)
