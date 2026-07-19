"""Unit tests for the shared population-summary prompt lines (WS4).

Both the market maker and the game theorist read the crowd through this one
string, so the herding fragment has to appear when the numbers exist and vanish
entirely when they do not — a prompt must never be handed an invented value.
"""
from __future__ import annotations

import pytest

from ai.prompts.simulation.population_summary import (
    build_game_theory_population_summary,
    build_market_maker_population_summary,
)
from ai.schemas.simulation.population import MarketPressureResult


def _pressure(**overrides) -> MarketPressureResult:
    base = dict(
        total_buy_pressure=0.62,
        total_sell_pressure=0.18,
        total_hold_percentage=0.20,
        weighted_capital_flow=0.44,
        dominant_emotion="greed",
        net_market_bias="bullish",
        bias_strength=0.72,
    )
    base.update(overrides)
    return MarketPressureResult(**base)


def test_market_maker_summary_keeps_its_original_fields() -> None:
    summary = build_market_maker_population_summary(_pressure())
    for fragment in ("Buy pressure: 62.0%", "Sell pressure: 18.0%", "Hold: 20.0%",
                     "Capital flow: +0.440", "Dominant emotion: greed", "Net bias: bullish"):
        assert fragment in summary


def test_game_theory_summary_keeps_its_original_fields() -> None:
    summary = build_game_theory_population_summary(_pressure())
    for fragment in ("Net bias: bullish", "strength=0.72", "Buy pressure: 62.0%",
                     "Sell pressure: 18.0%", "Capital flow: +0.440", "Emotion: greed"):
        assert fragment in summary


@pytest.mark.parametrize(
    "builder",
    [build_market_maker_population_summary, build_game_theory_population_summary],
)
def test_herding_fragment_shows_both_measures_signed(builder) -> None:
    summary = builder(_pressure(
        herding_intensity=0.67,
        herding_direction=0.67,
        capital_weighted_herding=-0.20,
    ))
    assert "+0.67 headcount" in summary
    assert "-0.20 capital" in summary
    assert "intensity 0.67" in summary


@pytest.mark.parametrize(
    "builder",
    [build_market_maker_population_summary, build_game_theory_population_summary],
)
def test_herding_fragment_is_absent_when_unmeasured(builder) -> None:
    summary = builder(_pressure())
    assert "Herding" not in summary
    assert "headcount" not in summary


@pytest.mark.parametrize(
    "builder",
    [build_market_maker_population_summary, build_game_theory_population_summary],
)
def test_intensity_is_omitted_but_directions_still_reported(builder) -> None:
    summary = builder(_pressure(herding_direction=0.5, capital_weighted_herding=0.4))
    assert "+0.50 headcount" in summary
    assert "intensity" not in summary
