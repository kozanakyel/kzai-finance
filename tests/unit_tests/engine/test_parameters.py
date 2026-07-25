"""θ schema + chromosome contract tests (plan 006 D2). Zero LLM, zero network."""
from __future__ import annotations

import pytest
from pydantic import ValidationError

from ai.config.simulation_config import DEFAULT_PERSONALITY_PROFILES
from ai.engine.parameters import (
    ARCHETYPE_ORDER,
    GENE_SPECS,
    N_ARCHETYPES,
    EngineParams,
    from_vector,
    to_vector,
)

# The pinned chromosome length: 3 archetype blocks of 6 + 11 scalars.
EXPECTED_GENE_COUNT = 3 * N_ARCHETYPES + 11


def test_archetype_order_matches_default_profiles():
    """The chromosome's archetype indexing must equal the shipped profile order."""
    assert ARCHETYPE_ORDER == tuple(p.type for p in DEFAULT_PERSONALITY_PROFILES)


def test_defaults_seeded_from_profiles():
    params = EngineParams()
    assert params.population_shares == [
        p.population_share for p in DEFAULT_PERSONALITY_PROFILES
    ]
    assert params.capital_shares == [
        p.capital_share for p in DEFAULT_PERSONALITY_PROFILES
    ]


def test_default_shares_sum_to_one():
    params = EngineParams()
    assert sum(params.population_shares) == pytest.approx(1.0)
    assert sum(params.capital_shares) == pytest.approx(1.0)


def test_share_renormalization():
    params = EngineParams(population_shares=[0.2, 0.2, 0.2, 0.2, 0.2, 0.2])
    assert sum(params.population_shares) == pytest.approx(1.0)
    # Ratios preserved: all equal in, all equal out.
    assert all(
        s == pytest.approx(params.population_shares[0])
        for s in params.population_shares
    )


def test_share_bounds_enforced():
    with pytest.raises(ValidationError):
        EngineParams(population_shares=[0.0, 0.2, 0.2, 0.2, 0.2, 0.2])
    with pytest.raises(ValidationError):
        EngineParams(capital_shares=[0.7, 0.06, 0.06, 0.06, 0.06, 0.06])


def test_share_list_length_enforced():
    with pytest.raises(ValidationError):
        EngineParams(population_shares=[0.5, 0.5])


def test_memory_window_bounds():
    with pytest.raises(ValidationError):
        EngineParams(memory_windows=[1, 30, 45, 20, 5, 2])   # below 2
    with pytest.raises(ValidationError):
        EngineParams(memory_windows=[3, 30, 45, 20, 5, 61])  # above 60


def test_scalar_gene_bounds():
    with pytest.raises(ValidationError):
        EngineParams(a_up=0.0)
    with pytest.raises(ValidationError):
        EngineParams(pareto_alpha=1.0)
    with pytest.raises(ValidationError):
        EngineParams(imitation_strength=1.5)


def test_gene_specs_pinned():
    """The chromosome cannot silently grow, shrink, or reorder (D2)."""
    assert len(GENE_SPECS) == EXPECTED_GENE_COUNT
    assert [spec.index for spec in GENE_SPECS] == list(range(EXPECTED_GENE_COUNT))
    # Archetype blocks come first, in ARCHETYPE_ORDER.
    for i, archetype in enumerate(ARCHETYPE_ORDER):
        assert GENE_SPECS[i].name == f"population_share:{archetype.value}"
        assert GENE_SPECS[N_ARCHETYPES + i].name == f"capital_share:{archetype.value}"
        assert GENE_SPECS[2 * N_ARCHETYPES + i].name == f"memory_window:{archetype.value}"
        assert GENE_SPECS[2 * N_ARCHETYPES + i].integer is True
    assert GENE_SPECS[-1].name == "activity_trend_coupling"


def test_vector_round_trip():
    params = EngineParams()
    vector = to_vector(params)
    assert len(vector) == len(GENE_SPECS)
    rebuilt = from_vector(vector)
    assert rebuilt == params


def test_from_vector_clips_to_bounds():
    vector = to_vector(EngineParams())
    a_up_index = next(s.index for s in GENE_SPECS if s.name == "a_up")
    vector[a_up_index] = 99.0                     # far above the upper bound
    rebuilt = from_vector(vector)
    assert rebuilt.a_up == pytest.approx(0.5)     # clipped, not rejected


def test_from_vector_rounds_integer_genes():
    vector = to_vector(EngineParams())
    window_index = next(
        s.index for s in GENE_SPECS if s.name.startswith("memory_window:")
    )
    vector[window_index] = 29.7
    rebuilt = from_vector(vector)
    assert rebuilt.memory_windows[0] == 30


def test_from_vector_wrong_length_raises():
    with pytest.raises(ValueError):
        from_vector([0.5] * (len(GENE_SPECS) - 1))


def test_from_vector_shares_stay_in_bounds_after_normalization():
    """Plan 009 theta.json regression: renormalizing a heavy share block used to
    push the smallest share below its lower bound, so the built EngineParams
    failed its own validators on a JSON round-trip."""
    vector = to_vector(EngineParams())
    # Five shares at the upper bound + one at the lower: plain proportional
    # renormalization would give 0.005 / 3.005 ≈ 0.00166 < 0.005.
    vector[0:N_ARCHETYPES] = [0.6, 0.6, 0.6, 0.6, 0.6, 0.005]
    rebuilt = from_vector(vector)
    assert sum(rebuilt.population_shares) == pytest.approx(1.0)
    assert all(0.005 <= s <= 0.6 for s in rebuilt.population_shares)
    # The pinned share sits exactly on its bound; the rest keep their ratios.
    assert min(rebuilt.population_shares) == pytest.approx(0.005)


def test_from_vector_result_survives_json_round_trip():
    vector = to_vector(EngineParams())
    vector[0:N_ARCHETYPES] = [0.6, 0.6, 0.6, 0.6, 0.6, 0.005]
    vector[N_ARCHETYPES:2 * N_ARCHETYPES] = [0.005, 0.005, 0.6, 0.6, 0.6, 0.6]
    rebuilt = from_vector(vector)
    restored = EngineParams.model_validate_json(rebuilt.model_dump_json())
    assert restored == rebuilt
