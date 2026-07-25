"""signals_to_params() — the load-bearing plan 007 tests. Zero LLM, zero network.

Pins the three §2 properties: identity at neutral, bounded by construction,
shares/memory windows untouchable.
"""
from __future__ import annotations

from itertools import product

import pytest

from ai.engine.parameter_mapping import signals_to_params
from ai.engine.parameters import GENE_SPECS, EngineParams
from ai.schemas.simulation.engine_mapping import EngineParameterSignals

# Corner values per signal — the mapping must stay in bounds at every corner.
_BIPOLAR = (-1.0, 0.0, 1.0)
_UNIPOLAR = (0.0, 1.0)


def test_identity_at_neutral():
    """All-zero signals map to exactly the tuned default theta."""
    assert signals_to_params(EngineParameterSignals()) == EngineParams()


def test_identity_at_neutral_with_custom_base():
    base = EngineParams(a_up=0.1, a_down=0.2, imitation_strength=0.5)
    assert signals_to_params(EngineParameterSignals(), base=base) == base


def test_determinism():
    signals = EngineParameterSignals(
        crowd_excitement=0.7, directional_bias=-0.3, news_shock=0.9, uncertainty=0.4
    )
    assert signals_to_params(signals) == signals_to_params(signals)


def test_every_corner_stays_within_gene_bounds():
    """Extreme signals can never leave the pinned GENE_SPECS bounds."""
    bounds = {spec.name: (spec.lower, spec.upper) for spec in GENE_SPECS}
    scalar_specs = [
        spec for spec in GENE_SPECS
        if ":" not in spec.name  # archetype-indexed genes are untouched (tested below)
    ]
    for excitement, bias, shock, uncertainty in product(
        _BIPOLAR, _BIPOLAR, _UNIPOLAR, _UNIPOLAR
    ):
        params = signals_to_params(
            EngineParameterSignals(
                crowd_excitement=excitement,
                directional_bias=bias,
                news_shock=shock,
                uncertainty=uncertainty,
            )
        )
        for spec in scalar_specs:
            value = getattr(params, spec.name)
            low, high = bounds[spec.name]
            assert low <= value <= high, (
                f"{spec.name}={value} outside [{low}, {high}] at signals "
                f"({excitement}, {bias}, {shock}, {uncertainty})"
            )


def test_shares_and_memory_windows_never_move():
    """A news day changes crowd behavior, not who the crowd is."""
    default = EngineParams()
    for excitement, bias, shock, uncertainty in product(
        _BIPOLAR, _BIPOLAR, _UNIPOLAR, _UNIPOLAR
    ):
        params = signals_to_params(
            EngineParameterSignals(
                crowd_excitement=excitement,
                directional_bias=bias,
                news_shock=shock,
                uncertainty=uncertainty,
            )
        )
        assert params.population_shares == default.population_shares
        assert params.capital_shares == default.capital_shares
        assert params.memory_windows == default.memory_windows


def test_excitement_direction():
    """Euphoria strengthens imitation and lowers the herding trigger."""
    base = EngineParams(imitation_strength=0.5, herding_threshold=0.3)
    euphoric = signals_to_params(
        EngineParameterSignals(crowd_excitement=1.0), base=base
    )
    fearful = signals_to_params(
        EngineParameterSignals(crowd_excitement=-1.0), base=base
    )
    assert euphoric.imitation_strength > base.imitation_strength
    assert euphoric.herding_threshold < base.herding_threshold
    assert fearful.imitation_strength < base.imitation_strength
    assert fearful.herding_threshold > base.herding_threshold


def test_directional_bias_direction():
    """Bullish read opens entry flow and closes exit flow; bearish mirrors."""
    base = EngineParams(eps_entry=0.0, eps_exit=0.0)
    bullish = signals_to_params(
        EngineParameterSignals(directional_bias=1.0), base=base
    )
    bearish = signals_to_params(
        EngineParameterSignals(directional_bias=-1.0), base=base
    )
    assert bullish.eps_entry > 0.0 > bullish.eps_exit
    assert bearish.eps_entry < 0.0 < bearish.eps_exit


def test_news_shock_direction():
    shocked = signals_to_params(EngineParameterSignals(news_shock=1.0))
    default = EngineParams()
    assert shocked.noise_sigma > default.noise_sigma
    assert shocked.base_active_fraction > default.base_active_fraction


def test_uncertainty_direction():
    uncertain = signals_to_params(EngineParameterSignals(uncertainty=1.0))
    default = EngineParams()
    assert uncertain.pareto_alpha > default.pareto_alpha
    assert uncertain.trend_beta < default.trend_beta


def test_result_is_a_valid_engine_params():
    """The tilt goes through the constructor, so every validator has run."""
    params = signals_to_params(
        EngineParameterSignals(crowd_excitement=1.0, news_shock=1.0)
    )
    assert isinstance(params, EngineParams)
    assert sum(params.population_shares) == pytest.approx(1.0)
    assert sum(params.capital_shares) == pytest.approx(1.0)
