"""Summary lines fed to the market maker and game theorist prompts.

Both agents used to build this string inline, which put prompt text inside an
agent and left two near-identical copies to drift apart. They differ only in
which fields they carry, so they live here side by side.

The herding fragment is appended only when the values exist: a population whose
impacts all collapse to zero has no herding to report, and the prompts must
never be handed a fabricated number.

``build_market_maker_evidence_summary`` is the same idea applied one step later
in the chain: the game theorist reads what the market maker *saw*, never what it
*concluded*. See that function for why.
"""
from __future__ import annotations

from ai.schemas.simulation.market_maker import MarketMakerDecision
from ai.schemas.simulation.population import MarketPressureResult


def _herding_fragment(pressure: MarketPressureResult) -> str:
    """', Herding: +0.67 headcount / -0.20 capital (intensity 0.67)' or ''."""
    if pressure.herding_direction is None or pressure.capital_weighted_herding is None:
        return ""
    intensity = (
        f" (intensity {pressure.herding_intensity:.2f})"
        if pressure.herding_intensity is not None
        else ""
    )
    return (
        f", Herding: {pressure.herding_direction:+.2f} headcount / "
        f"{pressure.capital_weighted_herding:+.2f} capital{intensity}"
    )


def build_market_maker_population_summary(pressure: MarketPressureResult) -> str:
    return (
        f"Buy pressure: {pressure.total_buy_pressure:.1%}, "
        f"Sell pressure: {pressure.total_sell_pressure:.1%}, "
        f"Hold: {pressure.total_hold_percentage:.1%}, "
        f"Capital flow: {pressure.weighted_capital_flow:+.3f}, "
        f"Dominant emotion: {pressure.dominant_emotion}, "
        f"Net bias: {pressure.net_market_bias}"
        f"{_herding_fragment(pressure)}"
    )


def build_game_theory_population_summary(pressure: MarketPressureResult) -> str:
    return (
        f"Net bias: {pressure.net_market_bias} "
        f"(strength={pressure.bias_strength:.2f}), "
        f"Buy pressure: {pressure.total_buy_pressure:.1%}, "
        f"Sell pressure: {pressure.total_sell_pressure:.1%}, "
        f"Capital flow: {pressure.weighted_capital_flow:+.3f}, "
        f"Emotion: {pressure.dominant_emotion}"
        f"{_herding_fragment(pressure)}"
    )


#: Market-maker fields withheld from the game theorist. These are the MM's own
#: directional conclusions; everything else it produced is evidence.
WITHHELD_FROM_GAME_THEORIST: tuple[str, ...] = ("short_term_bias", "long_term_bias")


def build_market_maker_evidence_summary(decision: MarketMakerDecision) -> str:
    """The market maker's *evidence*, with its verdict withheld.

    The game theorist runs after the market maker and consumes its decision —
    a documented dependency (see ``ai/agents/simulation/AGENTS.md``) and not one
    to undo. But it used to be handed ``Short-term bias: bullish`` directly, and
    then asked for a short-term bias of its own. Across the 12 stored runs of
    2026-08-15..28 the two agreed **12 times out of 12**. That is anchoring, not
    confirmation, and the report agent went on to weight the pair as two
    independent votes worth 0.60 against the population's 0.40.

    So the structural read still travels — crowded side, strategy, hunt zone, the
    risk that would break it — and the conclusion drawn from it does not. The
    game theorist has to reach its own.
    """
    return (
        f"Crowded side: {decision.crowded_side}, "
        f"Strategy: {decision.preferred_strategy}, "
        f"Liquidity hunt zone: {decision.liquidity_hunt_zone}, "
        f"Risk to that strategy: {decision.risk_to_strategy}, "
        f"Confidence in this model: {decision.utility_score:.2f}"
    )
