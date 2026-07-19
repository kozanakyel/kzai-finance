"""Population-summary lines fed to the market maker and game theorist prompts.

Both agents used to build this string inline, which put prompt text inside an
agent and left two near-identical copies to drift apart. They differ only in
which fields they carry, so they live here side by side.

The herding fragment is appended only when the values exist: a population whose
impacts all collapse to zero has no herding to report, and the prompts must
never be handed a fabricated number.
"""
from __future__ import annotations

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
