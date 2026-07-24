"""Transition-matrix generation tests (plan 006 D3/D4). Zero LLM, zero network."""
from __future__ import annotations

import numpy as np
import pytest

from ai.engine.parameters import (
    N_ARCHETYPES,
    N_STATES,
    STATE_ORDER,
    AgentState,
    EngineParams,
)
from ai.engine.population_engine import build_transition_matrices

_WATCHING = STATE_ORDER.index(AgentState.WATCHING)
_ACCUMULATING = STATE_ORDER.index(AgentState.ACCUMULATING)
_HOLDING = STATE_ORDER.index(AgentState.HOLDING)
_EXITING = STATE_ORDER.index(AgentState.EXITING)
_PANIC = STATE_ORDER.index(AgentState.PANIC_SELLING)


def _assert_row_stochastic(matrices: np.ndarray) -> None:
    assert matrices.shape == (N_ARCHETYPES, N_STATES, N_STATES)
    assert np.all(matrices >= 0.0)
    assert np.allclose(matrices.sum(axis=2), 1.0, atol=1e-12)


def test_row_stochastic_flat_regime():
    matrices = build_transition_matrices(EngineParams(), np.zeros(N_ARCHETYPES), 0.0)
    _assert_row_stochastic(matrices)


@pytest.mark.parametrize("trend", [-1.0, -0.5, 0.3, 1.0])
@pytest.mark.parametrize("herding", [-1.0, -0.4, 0.0, 0.4, 1.0])
def test_row_stochastic_under_randomized_signals(trend: float, herding: float):
    rng = np.random.default_rng(7)
    for _ in range(5):
        trends = np.clip(rng.normal(trend, 0.3, N_ARCHETYPES), -1.0, 1.0)
        matrices = build_transition_matrices(EngineParams(), trends, herding)
        _assert_row_stochastic(matrices)


def test_row_stochastic_extreme_genes():
    """Even maxed perturbation/imitation genes must keep rows stochastic."""
    params = EngineParams(
        eps_entry=0.3, eps_exit=0.3, imitation_strength=1.0, herding_threshold=0.05
    )
    matrices = build_transition_matrices(params, np.ones(N_ARCHETYPES), 0.99)
    _assert_row_stochastic(matrices)


def test_positive_trend_raises_entry_rate():
    baseline = build_transition_matrices(EngineParams(), np.zeros(N_ARCHETYPES), 0.0)
    rising = build_transition_matrices(EngineParams(), np.ones(N_ARCHETYPES), 0.0)
    assert np.all(
        rising[:, _WATCHING, _ACCUMULATING] > baseline[:, _WATCHING, _ACCUMULATING] - 1e-12
    )
    # And it must not touch the sell side.
    assert np.allclose(
        rising[:, _HOLDING, _EXITING], baseline[:, _HOLDING, _EXITING]
    )


def test_negative_trend_raises_exit_and_panic_rates():
    baseline = build_transition_matrices(EngineParams(), np.zeros(N_ARCHETYPES), 0.0)
    falling = build_transition_matrices(EngineParams(), -np.ones(N_ARCHETYPES), 0.0)
    assert np.all(
        falling[:, _HOLDING, _EXITING] > baseline[:, _HOLDING, _EXITING] - 1e-12
    )
    assert np.all(
        falling[:, _EXITING, _PANIC] >= baseline[:, _EXITING, _PANIC]
    )


def test_herding_above_threshold_shifts_neutral_mass():
    params = EngineParams(herding_threshold=0.3, imitation_strength=0.8)
    calm = build_transition_matrices(params, np.zeros(N_ARCHETYPES), 0.0)
    crowded_buy = build_transition_matrices(params, np.zeros(N_ARCHETYPES), 0.7)
    assert np.all(
        crowded_buy[:, _WATCHING, _ACCUMULATING] > calm[:, _WATCHING, _ACCUMULATING]
    )
    assert np.all(
        crowded_buy[:, _HOLDING, _ACCUMULATING] > calm[:, _HOLDING, _ACCUMULATING]
    )

    crowded_sell = build_transition_matrices(params, np.zeros(N_ARCHETYPES), -0.7)
    assert np.all(
        crowded_sell[:, _HOLDING, _EXITING] > calm[:, _HOLDING, _EXITING]
    )


def test_herding_below_threshold_no_imitation():
    params = EngineParams(herding_threshold=0.5)
    calm = build_transition_matrices(params, np.zeros(N_ARCHETYPES), 0.0)
    mild = build_transition_matrices(params, np.zeros(N_ARCHETYPES), 0.49)
    # Below the threshold only the ACCUM→FOMO euphoria gate reacts to h; the
    # neutral-state imitation rows must be untouched.
    assert np.allclose(
        mild[:, _WATCHING, _ACCUMULATING], calm[:, _WATCHING, _ACCUMULATING]
    )
    assert np.allclose(
        mild[:, _HOLDING, _ACCUMULATING], calm[:, _HOLDING, _ACCUMULATING]
    )
