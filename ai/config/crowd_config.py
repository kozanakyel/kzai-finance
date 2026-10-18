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

# The population the daily pipeline and the API default to. One constant,
# so the plan 019 switch from ``btc-v1`` (minted from the RNG stream) to ``btc-v2``
# (minted from the home folders, 38 people) is one line.
DEFAULT_POPULATION_ID = "btc-v2"      # since plan 019 stage 2; btc-v1 stays a scored record

# Plan 019: explicit head counts for the folder-minted population. ``head_counts(38)``
# from population_share would give the whale cohort one person; the owner's decision
# (2026-10-04) splits the whale into three people with the same total capital.
HEAD_COUNTS_V2: dict[str, int] = {
    FinancialPersonalityType.FOMO_TRADER.value: 9,
    FinancialPersonalityType.METHODICAL_INVESTOR.value: 7,
    FinancialPersonalityType.WHALE_ACCUMULATOR.value: 3,
    FinancialPersonalityType.CAUTIOUS_INVESTOR.value: 11,
    FinancialPersonalityType.SPECULATOR.value: 5,
    FinancialPersonalityType.PANIC_SELLER.value: 3,
}
POPULATION_SIZE_V2 = sum(HEAD_COUNTS_V2.values())   # 38

# Plan 019 stage 3: which archetypes of a folder-minted population decide with the
# judgement stack (evidence, read, conviction) instead of the checklist prompt. The
# cautious cohort piloted it (owner decision 6); every archetype followed once the
# pilot's gate was measured. A population without home folders (btc-v1) never uses it.
JUDGEMENT_ARCHETYPES: tuple[str, ...] = (
    FinancialPersonalityType.FOMO_TRADER.value,
    FinancialPersonalityType.METHODICAL_INVESTOR.value,
    FinancialPersonalityType.WHALE_ACCUMULATOR.value,
    FinancialPersonalityType.CAUTIOUS_INVESTOR.value,
    FinancialPersonalityType.SPECULATOR.value,
    FinancialPersonalityType.PANIC_SELLER.value,
)

# Round-robin order of the model pool. Personas are assigned so that every
# archetype has members on at least two models; the whale is pinned to the first.
# Frozen: btc-v1 (and btc-v2's first mint) came from this pool, and btc-v1's folders
# must stay equal to what it mints. The groq entries no longer run (provider removed
# 2026-10-08). btc-v2 runs every person on anthropic:claude-haiku-5-5 since 2026-10-18
# (its folders; scripts/mint_persona_homes.py::V2_MODEL_POOL).
MODEL_POOL_ORDER: tuple[str, ...] = (
    "openai:gpt-5-mini",
    "openai:gpt-5-nano",
    "groq:openai/gpt-oss-120b",
    "groq:openai/gpt-oss-20b",
)

# USD per million tokens (input, output), measured 2026-09-17 from the vendors'
# pricing pages. Used only to stamp an estimated cost on each stored call (the groq
# rows are history since 2026-10-08).
MODEL_PRICES_PER_M: dict[str, tuple[float, float]] = {
    "openai:gpt-5-mini": (0.25, 2.00),
    "openai:gpt-5-nano": (0.05, 0.40),
    "groq:openai/gpt-oss-120b": (0.15, 0.60),
    "groq:openai/gpt-oss-20b": (0.075, 0.30),
    # Anthropic list prices, 2026-10-08. Haiku 5.5 doubles to (0.50, 2.50) above a
    # 100K-token prompt; a persona or analyst prompt is far below that.
    "anthropic:claude-haiku-5-5": (0.10, 0.50),
    "anthropic:claude-sonnet-5-5": (2.00, 10.00),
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


class SubtypeTemplate(BaseModel):
    """What kind of FOMO trader, whale, ... a person is (plan 019 stage 1).

    The archetype says how someone tends to behave; the sub-type says what they read,
    which tools they hold, which standing orders they run, whether they move early
    (Round A) and how often they look. Ranges are drawn per person, seeded by
    ``<population>:<code>``, when a home folder is minted; the folder is the source
    afterwards. Prose for the prompt stack lives beside it in
    ``ai/prompts/simulation/personas/archetypes/<archetype>/subtypes/<name>.md``.
    """

    name: str
    archetype: str
    label: str
    count: int = Field(ge=1)
    # Sections read in full / as headlines. None = draw from the archetype template.
    reads: dict[str, str] | None = None
    round: str = "B"
    attention: tuple[float, float] = (0.6, 0.95)        # (base, big_move) probability of looking
    tools: dict = Field(default_factory=dict)            # core.domain.persona_home.Tools shape
    # Stage 2 standing orders, as ranges (lo, hi) drawn per person; None = none.
    stop_loss_pct: tuple[float, float] | None = None
    stop_sell_pct: float = 100.0
    take_profit_pct: tuple[float, float] | None = None
    take_profit_sell_pct: float = 50.0
    dca_weekday: int | None = None                       # 0 = Monday
    dca_pct_cash: tuple[float, float] | None = None
    rebalance_target: tuple[float, float] | None = None  # target BTC weight range
    rebalance_band: float = 0.08
    income_weekly_pct_of_start: tuple[float, float] | None = None   # weekly deposit as % of start equity
    income_weekday: int = 4                              # Friday pay
    # Stage 3 conviction -> size (% of cash for BUY, % of holdings for SELL).
    sizes_buy: tuple[float, float, float] = (5.0, 10.0, 20.0)
    sizes_sell: tuple[float, float, float] = (10.0, 25.0, 50.0)


_FOMO = FinancialPersonalityType.FOMO_TRADER.value
_METH = FinancialPersonalityType.METHODICAL_INVESTOR.value
_WHALE = FinancialPersonalityType.WHALE_ACCUMULATOR.value
_CAUT = FinancialPersonalityType.CAUTIOUS_INVESTOR.value
_SPEC = FinancialPersonalityType.SPECULATOR.value
_PANIC = FinancialPersonalityType.PANIC_SELLER.value

SUBTYPE_TEMPLATES: dict[str, SubtypeTemplate] = {
    t.name: t for t in (
        # ── FOMO (9) ────────────────────────────────────────────────────────
        SubtypeTemplate(name="feed_leader", archetype=_FOMO, label="Feed leader", count=1,
                        reads={"social_pulse": "full", "market_analysis": "headlines"}, round="A",
                        attention=(0.95, 1.0), tools={"read_section": 1},
                        stop_loss_pct=(5.0, 9.0), stop_sell_pct=80.0, take_profit_pct=(6.0, 12.0), take_profit_sell_pct=40.0,
                        income_weekly_pct_of_start=(0.5, 1.0), sizes_buy=(20.0, 45.0, 80.0), sizes_sell=(25.0, 50.0, 100.0)),
        SubtypeTemplate(name="influencer_follower", archetype=_FOMO, label="Influencer follower", count=4,
                        reads={"social_pulse": "full"}, attention=(0.75, 1.0), tools={},
                        stop_loss_pct=(4.0, 8.0), stop_sell_pct=80.0, take_profit_pct=(4.0, 10.0), take_profit_sell_pct=40.0,
                        income_weekly_pct_of_start=(0.5, 1.5), sizes_buy=(20.0, 40.0, 75.0), sizes_sell=(25.0, 50.0, 100.0)),
        SubtypeTemplate(name="etf_wave_newcomer", archetype=_FOMO, label="ETF-wave newcomer", count=2,
                        reads={"social_pulse": "headlines", "market_analysis": "full"}, attention=(0.6, 0.95), tools={},
                        stop_loss_pct=(8.0, 14.0), stop_sell_pct=60.0, take_profit_pct=(10.0, 18.0), take_profit_sell_pct=30.0,
                        income_weekly_pct_of_start=(1.0, 2.0), sizes_buy=(15.0, 30.0, 60.0), sizes_sell=(20.0, 40.0, 80.0)),
        SubtypeTemplate(name="revenge_trader", archetype=_FOMO, label="Revenge trader", count=2,
                        reads={"social_pulse": "full", "technical_trading": "headlines"}, attention=(0.85, 1.0), tools={},
                        stop_loss_pct=(3.0, 6.0), stop_sell_pct=100.0, take_profit_pct=(3.0, 7.0), take_profit_sell_pct=50.0,
                        income_weekly_pct_of_start=(0.5, 1.0), sizes_buy=(30.0, 60.0, 90.0), sizes_sell=(30.0, 60.0, 100.0)),
        # ── Methodical (7) ──────────────────────────────────────────────────
        SubtypeTemplate(name="dca_saver", archetype=_METH, label="DCA saver", count=2,
                        reads={"macro_economic": "headlines", "market_analysis": "headlines"}, attention=(0.3, 0.7), tools={},
                        dca_weekday=0, dca_pct_cash=(2.0, 4.0), income_weekly_pct_of_start=(0.3, 0.6),
                        sizes_buy=(3.0, 6.0, 10.0), sizes_sell=(5.0, 10.0, 20.0)),
        SubtypeTemplate(name="on_chain_analyst", archetype=_METH, label="On-chain analyst", count=2,
                        reads={"market_analysis": "full", "technical_trading": "full", "macro_economic": "headlines"},
                        attention=(0.7, 0.95), tools={"web_search": {"per_day": 1, "topic": "news"}, "read_section": 2},
                        rebalance_target=(0.55, 0.7), rebalance_band=0.1,
                        sizes_buy=(5.0, 10.0, 15.0), sizes_sell=(10.0, 20.0, 40.0)),
        SubtypeTemplate(name="macro_liquidity", archetype=_METH, label="Macro liquidity", count=2,
                        reads={"macro_economic": "full", "regulatory_political": "headlines", "market_analysis": "headlines"},
                        attention=(0.6, 0.9), tools={"read_section": 2}, rebalance_target=(0.5, 0.7), rebalance_band=0.1,
                        sizes_buy=(5.0, 10.0, 15.0), sizes_sell=(10.0, 20.0, 40.0)),
        SubtypeTemplate(name="trend_follower", archetype=_METH, label="Trend follower", count=1,
                        reads={"technical_trading": "full", "market_analysis": "headlines"}, attention=(0.8, 1.0),
                        tools={"price_history": 1}, stop_loss_pct=(12.0, 18.0), stop_sell_pct=40.0,
                        sizes_buy=(5.0, 10.0, 15.0), sizes_sell=(10.0, 25.0, 40.0)),
        # ── Whale (3) ───────────────────────────────────────────────────────
        SubtypeTemplate(name="family_office", archetype=_WHALE, label="Family office", count=1,
                        reads={"macro_economic": "full", "regulatory_political": "full", "market_analysis": "full", "geopolitical_global": "headlines"},
                        round="A", attention=(0.9, 1.0), tools={"web_search": {"per_day": 1, "topic": "finance"}, "read_section": 2},
                        rebalance_target=(0.55, 0.7), rebalance_band=0.12, sizes_buy=(5.0, 12.0, 25.0), sizes_sell=(3.0, 8.0, 15.0)),
        SubtypeTemplate(name="og_holder", archetype=_WHALE, label="OG holder", count=1,
                        reads={"macro_economic": "headlines", "regulatory_political": "full", "social_pulse": "headlines"},
                        round="A", attention=(0.7, 1.0), tools={"read_section": 1},
                        take_profit_pct=(25.0, 40.0), take_profit_sell_pct=10.0, sizes_buy=(3.0, 8.0, 15.0), sizes_sell=(3.0, 8.0, 15.0)),
        SubtypeTemplate(name="corporate_treasury", archetype=_WHALE, label="Corporate treasury", count=1,
                        reads={"macro_economic": "full", "regulatory_political": "full"}, round="A", attention=(0.5, 0.9),
                        tools={}, dca_weekday=0, dca_pct_cash=(3.0, 6.0), income_weekly_pct_of_start=(0.4, 0.8),
                        sizes_buy=(3.0, 6.0, 12.0), sizes_sell=(1.0, 2.0, 4.0)),
        # ── Cautious (11) ───────────────────────────────────────────────────
        SubtypeTemplate(name="capital_preserver", archetype=_CAUT, label="Capital preserver", count=3,
                        reads={"macro_economic": "full", "regulatory_political": "headlines", "geopolitical_global": "headlines"},
                        attention=(0.5, 0.9), tools={}, stop_loss_pct=(6.0, 10.0), stop_sell_pct=50.0,
                        rebalance_target=(0.2, 0.35), rebalance_band=0.08, sizes_buy=(2.0, 5.0, 10.0), sizes_sell=(5.0, 12.0, 25.0)),
        SubtypeTemplate(name="regulatory_worrier", archetype=_CAUT, label="Regulatory worrier", count=3,
                        reads={"regulatory_political": "full", "macro_economic": "full", "geopolitical_global": "headlines"},
                        attention=(0.55, 0.95), tools={"web_search": {"per_day": 2, "topic": "news"}, "read_section": 2},
                        stop_loss_pct=(8.0, 12.0), stop_sell_pct=50.0, sizes_buy=(3.0, 6.0, 9.0), sizes_sell=(6.0, 12.0, 20.0)),
        SubtypeTemplate(name="sleep_at_night_parent", archetype=_CAUT, label="Sleep-at-night parent", count=3,
                        reads={"macro_economic": "headlines", "regulatory_political": "headlines"}, attention=(0.3, 0.8),
                        tools={}, stop_loss_pct=(10.0, 15.0), stop_sell_pct=50.0, income_weekly_pct_of_start=(0.3, 0.8),
                        sizes_buy=(2.0, 4.0, 8.0), sizes_sell=(5.0, 10.0, 25.0)),
        SubtypeTemplate(name="skeptic", archetype=_CAUT, label="Skeptic", count=2,
                        reads={"macro_economic": "full", "regulatory_political": "full", "market_analysis": "headlines"},
                        attention=(0.5, 0.9), tools={"read_section": 1}, take_profit_pct=(8.0, 15.0), take_profit_sell_pct=25.0,
                        sizes_buy=(1.0, 2.0, 4.0), sizes_sell=(8.0, 15.0, 25.0)),
        # ── Speculator (5) ──────────────────────────────────────────────────
        SubtypeTemplate(name="breakout_trader", archetype=_SPEC, label="Breakout trader", count=2,
                        reads={"technical_trading": "full", "market_analysis": "headlines"}, attention=(0.9, 1.0),
                        tools={"price_history": 1}, stop_loss_pct=(2.5, 5.0), stop_sell_pct=100.0,
                        take_profit_pct=(6.0, 10.0), take_profit_sell_pct=50.0, sizes_buy=(25.0, 50.0, 80.0), sizes_sell=(50.0, 75.0, 100.0)),
        SubtypeTemplate(name="news_trader", archetype=_SPEC, label="News trader", count=2,
                        reads={"market_analysis": "full", "technical_trading": "headlines", "social_pulse": "headlines"},
                        round="A", attention=(0.9, 1.0), tools={"web_search": {"per_day": 3, "topic": "news"}, "read_section": 2},
                        stop_loss_pct=(3.0, 5.0), stop_sell_pct=100.0, take_profit_pct=(6.0, 10.0), take_profit_sell_pct=60.0,
                        sizes_buy=(20.0, 45.0, 80.0), sizes_sell=(50.0, 75.0, 100.0)),
        SubtypeTemplate(name="fader", archetype=_SPEC, label="Fader", count=1,
                        reads={"technical_trading": "full", "market_analysis": "full"}, attention=(0.85, 1.0),
                        tools={"price_history": 1}, stop_loss_pct=(3.0, 5.0), stop_sell_pct=100.0,
                        take_profit_pct=(4.0, 8.0), take_profit_sell_pct=60.0, sizes_buy=(20.0, 40.0, 70.0), sizes_sell=(40.0, 70.0, 100.0)),
        # ── Panic (3) ───────────────────────────────────────────────────────
        SubtypeTemplate(name="doom_scroller", archetype=_PANIC, label="Doom-scroller", count=1,
                        reads={"social_pulse": "full", "geopolitical_global": "headlines"}, attention=(0.9, 1.0),
                        tools={}, stop_loss_pct=(2.0, 4.0), stop_sell_pct=80.0, income_weekly_pct_of_start=(0.5, 1.0),
                        sizes_buy=(10.0, 20.0, 40.0), sizes_sell=(40.0, 70.0, 100.0)),
        SubtypeTemplate(name="survivor_2022", archetype=_PANIC, label="2022 survivor", count=1,
                        reads={"regulatory_political": "full", "social_pulse": "headlines", "geopolitical_global": "headlines"},
                        attention=(0.7, 1.0), tools={"read_section": 1}, stop_loss_pct=(3.0, 5.0), stop_sell_pct=100.0,
                        sizes_buy=(10.0, 20.0, 35.0), sizes_sell=(50.0, 80.0, 100.0)),
        SubtypeTemplate(name="liquidated_newbie", archetype=_PANIC, label="Liquidated newbie", count=1,
                        reads={"social_pulse": "full", "market_analysis": "headlines"}, attention=(0.8, 1.0), tools={},
                        stop_loss_pct=(2.0, 4.0), stop_sell_pct=100.0, income_weekly_pct_of_start=(0.5, 1.0),
                        sizes_buy=(10.0, 25.0, 50.0), sizes_sell=(40.0, 70.0, 100.0)),
    )
}


def subtypes_of(archetype: str) -> list[SubtypeTemplate]:
    """The archetype's sub-types in registry order (the order codes are assigned in)."""
    return [t for t in SUBTYPE_TEMPLATES.values() if t.archetype == archetype]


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
