"""Pareto capital sampling tests (plan 006 §2). Zero LLM, zero network."""
from __future__ import annotations

import numpy as np
import pytest

from ai.engine.parameters import N_ARCHETYPES, EngineParams, EngineStructure
from ai.engine.population_engine import sample_population
from core.analytics import hill_tail_index


def _rng(seed: int = 42) -> np.random.Generator:
    return np.random.Generator(np.random.PCG64(seed))


def test_archetype_capital_sums_match_shares_exactly():
    params = EngineParams()
    structure = EngineStructure()
    archetype, _, capital = sample_population(params, structure, _rng())
    for i in range(N_ARCHETYPES):
        assert capital[archetype == i].sum() == pytest.approx(
            params.capital_shares[i], abs=1e-12
        )
    assert capital.sum() == pytest.approx(1.0)


def test_population_counts_follow_shares():
    params = EngineParams()
    structure = EngineStructure(n_agents=384)
    archetype, _, _ = sample_population(params, structure, _rng())
    for i in range(N_ARCHETYPES):
        expected = max(1, round(params.population_shares[i] * structure.n_agents))
        assert int((archetype == i).sum()) == expected


def test_every_archetype_has_at_least_one_agent():
    params = EngineParams()
    structure = EngineStructure(n_agents=N_ARCHETYPES)  # pathologically small
    archetype, _, _ = sample_population(params, structure, _rng())
    assert set(np.unique(archetype)) == set(range(N_ARCHETYPES))


def test_same_seed_identical_population():
    params = EngineParams()
    structure = EngineStructure()
    a1, s1, c1 = sample_population(params, structure, _rng(7))
    a2, s2, c2 = sample_population(params, structure, _rng(7))
    assert np.array_equal(a1, a2)
    assert np.array_equal(s1, s2)
    assert np.array_equal(c1, c2)


def test_pareto_tail_index_close_to_alpha():
    """On a large single-archetype sample, the Hill index should sit near α.

    Loose tolerance: the Hill estimator is noisy and the draws are shifted
    (1 + Pareto). This asserts the distribution *family*, not the exact value.
    """
    alpha = 1.5
    rng = _rng(123)
    # The +1 shift does not change the asymptotic tail index.
    draws = 1.0 + rng.pareto(alpha, 20_000)
    estimate = hill_tail_index(list(draws), side="right")
    assert estimate is not None
    assert estimate == pytest.approx(alpha, rel=0.3)


def test_capital_is_heavy_tailed_within_archetype():
    """The top agent should hold far more than an equal split — Pareto lumpiness."""
    params = EngineParams()
    structure = EngineStructure(n_agents=384)
    archetype, _, capital = sample_population(params, structure, _rng(11))
    cohort = capital[archetype == 0]
    equal_split = params.capital_shares[0] / cohort.size
    assert cohort.max() > 3.0 * equal_split
