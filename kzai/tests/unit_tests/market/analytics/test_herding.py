"""Herding measures |D-S|/N and (D-S)/N — the Kamyab ABM crowd statistics."""
from __future__ import annotations

import pytest

from app.market.analytics.stylized_facts import herding_direction, herding_intensity


def test_balanced_crowd_has_zero_intensity() -> None:
    assert herding_intensity(3, 3, 6) == pytest.approx(0.0)
    assert herding_direction(3, 3, 6) == pytest.approx(0.0)


def test_unanimous_buyers() -> None:
    assert herding_intensity(6, 0, 6) == pytest.approx(1.0)
    assert herding_direction(6, 0, 6) == pytest.approx(1.0)


def test_unanimous_sellers_intensity_is_direction_agnostic() -> None:
    """Intensity measures how one-sided, not which side."""
    assert herding_intensity(0, 6, 6) == pytest.approx(1.0)
    assert herding_direction(0, 6, 6) == pytest.approx(-1.0)


def test_everyone_holds_is_zero_not_none() -> None:
    """All-HOLD is a real, measurable state: no crowd pressure either way."""
    assert herding_intensity(0, 0, 6) == pytest.approx(0.0)
    assert herding_direction(0, 0, 6) == pytest.approx(0.0)


def test_partial_lean() -> None:
    assert herding_intensity(4, 2, 6) == pytest.approx(1 / 3)
    assert herding_direction(4, 2, 6) == pytest.approx(1 / 3)


def test_direction_stays_within_bounds() -> None:
    for demand, supply in [(0, 6), (1, 5), (3, 3), (5, 1), (6, 0)]:
        value = herding_direction(demand, supply, 6)
        assert -1.0 <= value <= 1.0


def test_empty_population_returns_none() -> None:
    assert herding_intensity(0, 0, 0) is None
    assert herding_direction(0, 0, 0) is None


def test_accepts_capital_weighted_inputs() -> None:
    """The same functions serve capital-weighted pressure, not just head counts."""
    assert herding_intensity(0.7, 0.2, 1.0) == pytest.approx(0.5)
    assert herding_direction(0.7, 0.2, 1.0) == pytest.approx(0.5)
