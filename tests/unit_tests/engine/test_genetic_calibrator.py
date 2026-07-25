"""GA calibrator mechanics (plan 009). Zero LLM, zero network, zero I/O.

Mechanics only — the M3 science claim ("calibrated θ beats the default
out-of-sample on real data") lives in the ``engine-calibrate`` CLI report,
never in a test that would go red on an honest negative result. Tiny configs
keep the whole module fast.
"""
from __future__ import annotations

import math

import numpy as np
import pytest

from ai.engine.calibration import (
    GAConfig,
    calibrate,
    evaluate_theta,
    gene_deltas,
    split_windows,
    walk_forward_check,
)
from ai.engine.calibration.genetic_calibrator import (
    _LOWERS,
    _UPPERS,
    _crossover,
    _initial_population,
    _mutate,
    _tournament,
)
from ai.engine.parameters import GENE_SPECS, EngineParams, to_vector
from core.analytics import compute_stylized_facts

TINY = GAConfig(
    population_size=6, generations=3, replications=1, steps=60, elite_count=2
)


def _real_prices(n: int = 200) -> list[float]:
    """Deterministic, non-degenerate pseudo-price series (no RNG needed)."""
    prices = [100.0]
    for i in range(n):
        move = 0.01 * math.sin(i * 0.7) + 0.003 * math.sin(i * 3.1) - 0.0005
        prices.append(prices[-1] * (1.0 + move))
    return prices


# ── split_windows (D1) ───────────────────────────────────────────────────────

def test_split_windows_disjoint_and_recent():
    closes = [float(i) for i in range(300)]
    window_a, window_b = split_windows(closes, holdout=80)
    assert len(window_a) == 220
    assert len(window_b) == 80
    assert window_a + window_b == closes           # disjoint, order preserved
    assert window_b == closes[-80:]                # B is the most recent block


def test_split_windows_guards():
    with pytest.raises(ValueError, match="holdout"):
        split_windows([1.0] * 400, holdout=59)
    with pytest.raises(ValueError, match="calibration window"):
        split_windows([1.0] * 250, holdout=60)     # 190 left < 200


# ── evaluate_theta (D7) ──────────────────────────────────────────────────────

def test_evaluate_theta_deterministic_and_mean_consistent():
    real = compute_stylized_facts(prices=_real_prices(), label="real")
    first = evaluate_theta(EngineParams(), real, seeds=[1, 2, 3], steps=60)
    second = evaluate_theta(EngineParams(), real, seeds=[1, 2, 3], steps=60)
    assert first == second
    assert len(first.per_replication) == 3
    assert first.fitness == pytest.approx(
        sum(first.per_replication) / len(first.per_replication)
    )
    assert first.mean_contributions            # something was computable
    assert all(v >= 0.0 for v in first.mean_contributions.values())


def test_evaluate_theta_requires_seeds():
    real = compute_stylized_facts(prices=_real_prices(), label="real")
    with pytest.raises(ValueError, match="seed"):
        evaluate_theta(EngineParams(), real, seeds=[])


# ── operators (D5/D6) ────────────────────────────────────────────────────────

def test_initial_population_warm_start_and_bounds():
    rng = np.random.Generator(np.random.PCG64(7))
    population = _initial_population(rng, 10)
    assert population.shape == (10, len(GENE_SPECS))
    assert population[0].tolist() == to_vector(EngineParams())
    assert (population >= _LOWERS - 1e-12).all()
    assert (population <= _UPPERS + 1e-12).all()


def test_operators_deterministic_and_in_bounds():
    rng_a = np.random.Generator(np.random.PCG64(11))
    rng_b = np.random.Generator(np.random.PCG64(11))
    parent_a = _initial_population(rng_a, 4)[2]
    parent_b = _initial_population(rng_b, 4)[2]
    assert parent_a.tolist() == parent_b.tolist()

    child_a1, child_b1 = _crossover(rng_a, parent_a, parent_b, rate=1.0)
    child_a2, child_b2 = _crossover(rng_b, parent_a, parent_b, rate=1.0)
    assert child_a1.tolist() == child_a2.tolist()
    assert child_b1.tolist() == child_b2.tolist()

    mutated_1 = _mutate(rng_a, child_a1, rate=1.0, scale=0.5)
    mutated_2 = _mutate(rng_b, child_a2, rate=1.0, scale=0.5)
    assert mutated_1.tolist() == mutated_2.tolist()
    assert (mutated_1 >= _LOWERS).all() and (mutated_1 <= _UPPERS).all()


def test_crossover_rate_zero_passes_parents_through():
    rng = np.random.Generator(np.random.PCG64(3))
    a = np.asarray(to_vector(EngineParams()))
    b = _initial_population(np.random.Generator(np.random.PCG64(5)), 2)[1]
    child_a, child_b = _crossover(rng, a, b, rate=0.0)
    assert child_a.tolist() == a.tolist()
    assert child_b.tolist() == b.tolist()


def test_tournament_picks_the_fittest_contestant():
    rng = np.random.Generator(np.random.PCG64(1))
    fitnesses = np.asarray([5.0, 1.0, 3.0, 4.0])
    # k = population size ⇒ every individual competes ⇒ global best must win.
    assert _tournament(rng, fitnesses, k=4) == 1


# ── calibrate() ──────────────────────────────────────────────────────────────

def test_calibrate_deterministic():
    closes = _real_prices()
    first = calibrate(closes, config=TINY, ga_seed=42, engine_seed=100)
    second = calibrate(closes, config=TINY, ga_seed=42, engine_seed=100)

    def _strip_timing(result):
        payload = result.model_dump()
        for record in payload["generations"]:
            record.pop("elapsed_ms")
        return payload

    assert _strip_timing(first) == _strip_timing(second)


def test_calibrate_mechanics():
    closes = _real_prices()
    seen: list[int] = []
    result = calibrate(
        closes,
        config=TINY,
        ga_seed=42,
        engine_seed=100,
        on_generation=lambda record: seen.append(record.generation),
    )

    # Callback fired once per generation, in order, matching the result.
    assert seen == [0, 1, 2]
    assert [r.generation for r in result.generations] == [0, 1, 2]

    # Elitism (D4): best fitness is monotone non-increasing.
    bests = [r.best_fitness for r in result.generations]
    assert all(later <= earlier for earlier, later in zip(bests, bests[1:]))

    # Warm start (D6): the default θ is in generation 0, so gen-0 best can
    # never exceed the default's fitness — and the final best never exceeds it.
    assert result.generations[0].best_fitness <= result.default_fitness
    assert result.best_fitness <= result.default_fitness
    assert result.best_fitness == pytest.approx(bests[-1])

    # Every best θ is a valid phenotype: scalars within gene bounds.
    for record in result.generations:
        vector = to_vector(record.best_params)
        for spec, value in zip(GENE_SPECS, vector):
            if spec.name.startswith(("population_share:", "capital_share:")):
                continue  # simplex repair may exceed the *search* bound
            assert spec.lower - 1e-9 <= value <= spec.upper + 1e-9

    # Fitness stats are internally consistent.
    for record in result.generations:
        assert record.best_fitness <= record.mean_fitness <= record.worst_fitness
        assert record.evaluations > 0

    # theta.json contract: every best θ survives a round-trip through its own
    # JSON (the --params-file path), including share blocks the GA pushed to
    # extremes (plan 009 regression).
    for record in result.generations:
        restored = EngineParams.model_validate_json(
            record.best_params.model_dump_json()
        )
        assert restored == record.best_params


# ── walk_forward_check ───────────────────────────────────────────────────────

def test_walk_forward_field_consistency():
    closes = _real_prices(320)
    window_a, window_b = split_windows(closes, holdout=100)
    report = walk_forward_check(
        EngineParams(noise_sigma=0.02),
        EngineParams(),
        window_a,
        window_b,
        holdout_seed_base=500,
        in_sample_seeds=[1, 2],
        steps=60,
    )
    assert report.holdout_seed_base == 500
    assert report.beats_default_out_of_sample == (
        report.calibrated_out_of_sample.fitness
        < report.default_out_of_sample.fitness
    )
    for evaluation in (
        report.calibrated_in_sample,
        report.default_in_sample,
        report.calibrated_out_of_sample,
        report.default_out_of_sample,
    ):
        assert len(evaluation.per_replication) == 2


# ── gene_deltas ──────────────────────────────────────────────────────────────

def test_gene_deltas_identity_is_zero():
    deltas = gene_deltas(EngineParams())
    assert len(deltas) == len(GENE_SPECS)
    assert [d.name for d in deltas] == [spec.name for spec in GENE_SPECS]
    assert all(d.delta == 0.0 for d in deltas)


def test_gene_deltas_reports_moves():
    calibrated = EngineParams(noise_sigma=0.02)
    deltas = {d.name: d for d in gene_deltas(calibrated)}
    moved = deltas["noise_sigma"]
    assert moved.default == pytest.approx(0.012)
    assert moved.calibrated == pytest.approx(0.02)
    assert moved.delta == pytest.approx(0.008)
    assert moved.pct_change == pytest.approx(0.008 / 0.012 * 100.0)


# ── config guards ────────────────────────────────────────────────────────────

def test_gaconfig_guards():
    with pytest.raises(ValueError):
        GAConfig(population_size=4, elite_count=4)
    with pytest.raises(ValueError):
        GAConfig(population_size=4, tournament_k=5)
