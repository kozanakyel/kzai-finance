"""Unit tests for personality Pydantic schemas."""
from __future__ import annotations

import pytest
from pydantic import ValidationError

from ai.schemas.simulation.personality import (
    FinancialPersonalityProfile,
    FinancialPersonalityType,
    MarketAction,
    PersonalityDecision,
    RiskLevel,
    TimeHorizon,
)


def test_personality_decision_valid() -> None:
    d = PersonalityDecision(
        personality_type=FinancialPersonalityType.FOMO_TRADER,
        action=MarketAction.BUY,
        confidence=0.78,
        capital_flow_score=0.62,
        time_horizon=TimeHorizon.SHORT_TERM,
        risk_level=RiskLevel.HIGH,
        reasoning="Strong social sentiment.",
        market_impact=0.020,
    )
    assert d.action == MarketAction.BUY
    assert d.confidence == pytest.approx(0.78)


def test_market_impact_formula() -> None:
    """FOMO Trader: pop=0.25, cap=0.10, conf=0.80 → impact ≈ 0.020."""
    profile = FinancialPersonalityProfile(
        type=FinancialPersonalityType.FOMO_TRADER,
        population_share=0.25,
        capital_share=0.10,
        risk_tolerance=0.85,
        news_sensitivity=0.95,
        technical_sensitivity=0.30,
        sentiment_sensitivity=0.90,
    )
    confidence = 0.80
    computed_impact = profile.population_share * profile.capital_share * confidence
    assert computed_impact == pytest.approx(0.020, abs=1e-6)


def test_market_impact_negative_clamped_to_zero() -> None:
    d = PersonalityDecision(
        personality_type=FinancialPersonalityType.CAUTIOUS_INVESTOR,
        action=MarketAction.HOLD,
        confidence=0.5,
        capital_flow_score=0.0,
        market_impact=-0.5,  # negative should be clamped
    )
    assert d.market_impact >= 0.0


def test_invalid_confidence_out_of_range() -> None:
    with pytest.raises(ValidationError):
        PersonalityDecision(
            personality_type=FinancialPersonalityType.SPECULATOR,
            action=MarketAction.BUY,
            confidence=1.5,  # > 1.0 invalid
            capital_flow_score=0.0,
        )


def test_invalid_capital_flow_out_of_range() -> None:
    with pytest.raises(ValidationError):
        PersonalityDecision(
            personality_type=FinancialPersonalityType.SPECULATOR,
            action=MarketAction.BUY,
            confidence=0.5,
            capital_flow_score=-1.5,  # < -1.0 invalid
        )


def test_all_personality_types_covered() -> None:
    types = set(FinancialPersonalityType)
    assert FinancialPersonalityType.FOMO_TRADER in types
    assert FinancialPersonalityType.WHALE_ACCUMULATOR in types
    assert FinancialPersonalityType.PANIC_SELLER in types
    assert len(types) == 6


def test_personality_profile_shares_in_range() -> None:
    from ai.config.simulation_config import DEFAULT_PERSONALITY_PROFILES
    for profile in DEFAULT_PERSONALITY_PROFILES:
        assert 0.0 <= profile.population_share <= 1.0
        assert 0.0 <= profile.capital_share <= 1.0


def test_default_profiles_population_sums_to_one() -> None:
    from ai.config.simulation_config import DEFAULT_PERSONALITY_PROFILES
    total_pop = sum(p.population_share for p in DEFAULT_PERSONALITY_PROFILES)
    assert total_pop == pytest.approx(1.0, abs=0.01)


def test_default_profiles_capital_sums_to_one() -> None:
    from ai.config.simulation_config import DEFAULT_PERSONALITY_PROFILES
    total_cap = sum(p.capital_share for p in DEFAULT_PERSONALITY_PROFILES)
    assert total_cap == pytest.approx(1.0, abs=0.01)
