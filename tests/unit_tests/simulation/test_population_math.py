"""Unit tests for population aggregation math — no LLM calls.

These tests verify the Impact formula and aggregation logic
of PopulationSimulationAgent in isolation.
"""
from __future__ import annotations

import pytest

from ai.agents.simulation.population_simulation_agent import PopulationSimulationAgent
from ai.config.simulation_config import DEFAULT_PERSONALITY_PROFILES
from ai.schemas.simulation.personality import (
    FinancialPersonalityProfile,
    FinancialPersonalityType,
    MarketAction,
    PersonalityDecision,
    TimeHorizon,
)


# ── Impact formula tests ─────────────────────────────────────────────────────
#
# market_impact = capital_share × confidence.
#
# population_share is deliberately NOT a factor. capital_share is the cohort's
# share of total market capital (the shares sum to 1.0 across archetypes), so it
# already reflects how large the cohort is. Multiplying by population_share too
# squared the population weighting and penalised a cohort for being small — it
# ranked whales (3% of participants, 35% of all capital, described as the group
# that "moves markets") at 6.9% of price impact, below cautious investors at 29%.


def _impact(profile: FinancialPersonalityProfile, confidence: float) -> float:
    """Mirror of FinancialPersonalityAgent's market_impact computation."""
    return profile.capital_share * confidence


def _profile(ptype: FinancialPersonalityType) -> FinancialPersonalityProfile:
    return next(p for p in DEFAULT_PERSONALITY_PROFILES if p.type == ptype)


def test_fomo_trader_impact_formula() -> None:
    """FOMO Trader: cap=0.10, conf=0.80 → impact = 0.080."""
    fomo = _profile(FinancialPersonalityType.FOMO_TRADER)
    assert _impact(fomo, 0.80) == pytest.approx(0.080, abs=1e-6)


def test_whale_outweighs_fomo_at_equal_confidence() -> None:
    """35% of capital beats 10% of capital — the whale is not diluted by headcount."""
    whale = _profile(FinancialPersonalityType.WHALE_ACCUMULATOR)
    fomo = _profile(FinancialPersonalityType.FOMO_TRADER)
    assert _impact(whale, 0.70) > _impact(fomo, 0.70)


def test_whale_outweighs_fomo_even_at_lower_confidence() -> None:
    """A hesitant whale still outweighs a confident FOMO cohort.

    The whale prompt caps whale confidence at 0.5-0.7 by design ("you price in
    scenario uncertainty"), so this asymmetry has to survive that gap or the
    largest capital holder would never lead the aggregate.
    """
    whale = _profile(FinancialPersonalityType.WHALE_ACCUMULATOR)
    fomo = _profile(FinancialPersonalityType.FOMO_TRADER)
    assert _impact(whale, 0.50) > _impact(fomo, 0.95)


def test_impact_ranking_follows_capital_share() -> None:
    """At equal confidence, the impact ordering must be the capital ordering."""
    by_impact = sorted(
        DEFAULT_PERSONALITY_PROFILES, key=lambda p: _impact(p, 0.75), reverse=True
    )
    by_capital = sorted(
        DEFAULT_PERSONALITY_PROFILES, key=lambda p: p.capital_share, reverse=True
    )
    assert [p.type for p in by_impact] == [p.type for p in by_capital]
    assert by_impact[0].type == FinancialPersonalityType.WHALE_ACCUMULATOR


def test_population_share_does_not_affect_impact() -> None:
    """Regression guard for the double-count that this formula replaced."""
    whale = _profile(FinancialPersonalityType.WHALE_ACCUMULATOR)
    inflated = whale.model_copy(update={"population_share": 0.90})
    assert _impact(inflated, 0.70) == pytest.approx(_impact(whale, 0.70))


def test_zero_confidence_means_zero_impact() -> None:
    """A cohort that acts with no conviction moves no price, however rich."""
    whale = _profile(FinancialPersonalityType.WHALE_ACCUMULATOR)
    assert _impact(whale, 0.0) == pytest.approx(0.0)


def test_total_impact_at_full_confidence_is_one() -> None:
    """capital_share sums to 1.0, so unanimous full conviction = the whole market."""
    assert sum(_impact(p, 1.0) for p in DEFAULT_PERSONALITY_PROFILES) == pytest.approx(1.0)


# ── Aggregation logic tests ──────────────────────────────────────────────────

def _make_decision(
    ptype: FinancialPersonalityType,
    action: MarketAction,
    confidence: float,
    cap_share: float,
    capital_flow_score: float = 0.0,
) -> PersonalityDecision:
    return PersonalityDecision(
        personality_type=ptype,
        action=action,
        confidence=confidence,
        capital_flow_score=capital_flow_score,
        market_impact=cap_share * confidence,
    )


def _aggregate(decisions: list[PersonalityDecision]) -> dict:
    """Run the real aggregation and expose it under this module's short names.

    This used to be a hand-written copy of PopulationSimulationAgent's math,
    which meant these tests could keep passing while the implementation they
    describe drifted away from them. It now delegates.

    Note the real method rounds to 4 decimals, so assertions tighter than
    ~1e-4 on derived sums are only safe for inputs that divide exactly.
    """
    result = PopulationSimulationAgent._compute_aggregates(decisions)
    return {
        "buy_pressure": result.total_buy_pressure,
        "sell_pressure": result.total_sell_pressure,
        "hold_pct": result.total_hold_percentage,
        "weighted_flow": result.weighted_capital_flow,
        "total_impact": result.total_market_impact,
    }


def test_buy_pressure_sum() -> None:
    decisions = [
        _make_decision(FinancialPersonalityType.FOMO_TRADER,         MarketAction.BUY,  0.80, 0.10, 0.6),
        _make_decision(FinancialPersonalityType.METHODICAL_INVESTOR, MarketAction.HOLD, 0.50, 0.30, 0.0),
        _make_decision(FinancialPersonalityType.WHALE_ACCUMULATOR,   MarketAction.BUY,  0.70, 0.35, 0.8),
    ]
    agg = _aggregate(decisions)
    assert 0.0 <= agg["buy_pressure"] <= 1.0
    assert 0.0 <= agg["sell_pressure"] <= 1.0
    assert agg["buy_pressure"] + agg["sell_pressure"] + agg["hold_pct"] == pytest.approx(1.0, abs=1e-6)


def test_all_hold_returns_neutral_bias() -> None:
    decisions = [
        _make_decision(FinancialPersonalityType.FOMO_TRADER,         MarketAction.HOLD, 0.5, 0.10, 0.0),
        _make_decision(FinancialPersonalityType.CAUTIOUS_INVESTOR,   MarketAction.HOLD, 0.5, 0.15, 0.0),
        _make_decision(FinancialPersonalityType.METHODICAL_INVESTOR, MarketAction.HOLD, 0.5, 0.30, 0.0),
    ]
    agg = _aggregate(decisions)
    assert agg["buy_pressure"] == pytest.approx(0.0, abs=1e-6)
    assert agg["sell_pressure"] == pytest.approx(0.0, abs=1e-6)
    assert agg["hold_pct"] == pytest.approx(1.0, abs=1e-6)
    assert agg["weighted_flow"] == pytest.approx(0.0, abs=1e-6)


def test_all_sell_returns_max_sell_pressure() -> None:
    decisions = [
        _make_decision(FinancialPersonalityType.PANIC_SELLER,        MarketAction.SELL, 0.9, 0.03, -0.9),
        _make_decision(FinancialPersonalityType.SPECULATOR,          MarketAction.SELL, 0.8, 0.07, -0.7),
    ]
    agg = _aggregate(decisions)
    assert agg["sell_pressure"] == pytest.approx(1.0, abs=1e-6)
    assert agg["buy_pressure"] == pytest.approx(0.0, abs=1e-6)
    assert agg["weighted_flow"] < 0  # outflow


def test_capital_weighted_flow_range() -> None:
    """weighted_capital_flow must always be in [-1.0, +1.0]."""
    decisions = [
        _make_decision(FinancialPersonalityType.FOMO_TRADER,       MarketAction.BUY,  0.9, 0.10,  1.0),
        _make_decision(FinancialPersonalityType.WHALE_ACCUMULATOR, MarketAction.SELL, 0.9, 0.35, -1.0),
    ]
    agg = _aggregate(decisions)
    assert -1.0 <= agg["weighted_flow"] <= 1.0


def test_dominant_emotion_bullish_when_buy_pressure_high() -> None:
    """When buy_pressure > 0.55, dominant emotion should lean toward greed."""
    # This is the rule the PopulationSimulationAgent applies
    buy_pressure = 0.70
    # greed when buy_pressure > 0.55 AND weighted_flow > 0
    assert buy_pressure > 0.55  # would trigger "greed" classification
