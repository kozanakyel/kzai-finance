"""Genetic calibrator — the M3 GA over the 29-gene θ chromosome (plan 009).

Searches ``GENE_SPECS`` space to minimize the mean stylized-facts distance
between engine-generated series and a real close series (calibration window A),
then :func:`walk_forward_check` re-scores the winner against the tuned default
on a disjoint holdout window B with fresh seeds. Pure numpy, zero LLM, zero
I/O — the CLI owns all file writing through the ``on_generation`` callback
seam (plan 009 §2).

Design decisions (plan 009):

* **D2 — common random numbers**: one fixed engine seed set is reused for
  every θ across all generations, so fitness is a deterministic function of
  the chromosome — fair θ-vs-θ comparison and full-run reproducibility. The
  holdout gate uses a disjoint fresh seed set, so a θ that only wins on its
  training noise fails honestly.
* **D3 — fitness cache** keyed on the rounded chromosome, sound because of D2.
* **D4 — elitism (2)**: best-fitness is monotone non-increasing — a mechanic
  tests can assert without asserting the science.
* **D5 — operators**: uniform crossover at rate 0.7; per-gene gaussian
  mutation with σ scaled to each gene's bounds width, clipped in the operator.
  Integer genes stay float in the genotype; :func:`from_vector` rounds and the
  share-simplex validator repairs at phenotype time.
* **D6 — warm start**: individual 0 of generation 0 is the tuned default θ,
  so with elitism the GA can never end worse than the default in-sample.
* **D7 — fitness bypasses ``realism()``**: the real fingerprint is computed
  once per calibration, not once per θ.

The M3 exit criterion (calibrated θ beats the default out-of-sample) is
*reported* by ``main.py engine-calibrate`` — never asserted in a unit test.
"""
from __future__ import annotations

import time
from typing import Callable, Sequence

import numpy as np
from pydantic import BaseModel, Field, model_validator

from ai.engine.parameters import (
    GENE_SPECS,
    EngineParams,
    EngineStructure,
    from_vector,
    to_vector,
)
from ai.engine.population_engine import replicate
from core.analytics import (
    StylizedFactsReport,
    compute_stylized_facts,
    stylized_facts_distance,
)

# Fresh-seed offset for the holdout gate (D2): far enough from any plausible
# replication count that the two seed sets can never overlap.
HOLDOUT_SEED_OFFSET = 10_000

# Window guards (D1): A must keep a tail-estimable shape after the split, and
# B must clear the Hill n >= 50 floor with margin.
MIN_CALIBRATION_WINDOW = 200
MIN_HOLDOUT_WINDOW = 60


# ── DTOs (python floats only, JSON-safe — the 006 D6 rule) ───────────────────

class GAConfig(BaseModel):
    """GA hyper-parameters. Defaults are the ROADMAP §7 operator set."""

    population_size: int = Field(default=50, ge=4)
    generations: int = Field(default=60, ge=1)
    tournament_k: int = Field(default=2, ge=1)
    crossover_rate: float = Field(default=0.7, ge=0.0, le=1.0)
    mutation_rate: float = Field(default=0.05, ge=0.0, le=1.0)
    mutation_scale: float = Field(default=0.10, gt=0.0, le=1.0)
    elite_count: int = Field(default=2, ge=0)
    replications: int = Field(default=10, ge=1)
    steps: int | None = None  # None → EngineStructure default (400)

    @model_validator(mode="after")
    def _check_sizes(self) -> "GAConfig":
        if self.elite_count >= self.population_size:
            raise ValueError("elite_count must be smaller than population_size")
        if self.tournament_k > self.population_size:
            raise ValueError("tournament_k cannot exceed population_size")
        return self


class ThetaEvaluation(BaseModel):
    """One θ scored against one real fingerprint over N replications."""

    fitness: float                                  # mean distance (minimize)
    per_replication: list[float]
    mean_contributions: dict[str, float] = Field(default_factory=dict)


class GenerationRecord(BaseModel):
    """One generation's summary — one jsonl line in the calibration log."""

    generation: int                                 # 0-based
    best_fitness: float
    mean_fitness: float
    worst_fitness: float
    best_params: EngineParams
    evaluations: int                                # cumulative engine runs
    elapsed_ms: float


class WalkForwardReport(BaseModel):
    """In-sample vs out-of-sample scoring of calibrated θ against the default.

    ``beats_default_out_of_sample`` is the M3 exit criterion — carried as data,
    asserted nowhere.
    """

    holdout_seed_base: int
    calibrated_in_sample: ThetaEvaluation
    default_in_sample: ThetaEvaluation
    calibrated_out_of_sample: ThetaEvaluation
    default_out_of_sample: ThetaEvaluation
    beats_default_out_of_sample: bool


class CalibrationResult(BaseModel):
    """Everything one ``calibrate()`` call produced."""

    config: GAConfig
    ga_seed: int
    engine_seed: int
    generations: list[GenerationRecord]
    best_params: EngineParams
    best_fitness: float
    default_fitness: float


class GeneDelta(BaseModel):
    """One gene's move from the baseline θ to the calibrated θ."""

    name: str
    default: float
    calibrated: float
    delta: float
    pct_change: float | None = None


# ── Windows (D1) ─────────────────────────────────────────────────────────────

def split_windows(
    closes: Sequence[float], holdout: int
) -> tuple[list[float], list[float]]:
    """Split closes into (calibration window A, holdout window B).

    B is the **most recent** ``holdout`` closes — the gate is walk-forward,
    not a random split. Guards keep both windows statistically usable.
    """
    if holdout < MIN_HOLDOUT_WINDOW:
        raise ValueError(
            f"holdout must be >= {MIN_HOLDOUT_WINDOW} closes, got {holdout}"
        )
    if len(closes) - holdout < MIN_CALIBRATION_WINDOW:
        raise ValueError(
            f"calibration window would be {len(closes) - holdout} closes; "
            f"need >= {MIN_CALIBRATION_WINDOW} (got {len(closes)} total, "
            f"holdout {holdout})"
        )
    series = [float(c) for c in closes]
    return series[:-holdout], series[-holdout:]


# ── Fitness (D7) ─────────────────────────────────────────────────────────────

def evaluate_theta(
    params: EngineParams,
    real_report: StylizedFactsReport,
    *,
    seeds: Sequence[int],
    steps: int | None = None,
    structure: EngineStructure | None = None,
) -> ThetaEvaluation:
    """Score one θ against a precomputed real fingerprint.

    ``replicate()`` → one ``StylizedFactsReport`` per replication → the WS1
    distance per replication → mean. ``mean_contributions`` averages each
    metric's weighted term across the replications where it was computable —
    the dashboard's "which stylized fact drives the distance" bars.
    """
    if not seeds:
        raise ValueError("evaluate_theta needs at least one seed")

    results = replicate(params, seeds=list(seeds), steps=steps, structure=structure)
    distances = [
        stylized_facts_distance(
            compute_stylized_facts(prices=r.prices, label=f"engine-seed-{r.seed}"),
            real_report,
        )
        for r in results
    ]

    contribution_sums: dict[str, float] = {}
    contribution_counts: dict[str, int] = {}
    for d in distances:
        for c in d.contributions:
            contribution_sums[c.metric] = contribution_sums.get(c.metric, 0.0) + c.contribution
            contribution_counts[c.metric] = contribution_counts.get(c.metric, 0) + 1

    per_replication = [d.distance for d in distances]
    return ThetaEvaluation(
        fitness=sum(per_replication) / len(per_replication),
        per_replication=per_replication,
        mean_contributions={
            metric: contribution_sums[metric] / contribution_counts[metric]
            for metric in sorted(contribution_sums)
        },
    )


# ── GA operators (D5) — module-private, deterministic under a seeded rng ─────

_LOWERS = np.asarray([spec.lower for spec in GENE_SPECS])
_UPPERS = np.asarray([spec.upper for spec in GENE_SPECS])
_WIDTHS = _UPPERS - _LOWERS


def _initial_population(rng: np.random.Generator, size: int) -> np.ndarray:
    """Warm start (D6): row 0 is the tuned default θ, the rest uniform-random."""
    population = np.empty((size, len(GENE_SPECS)), dtype=float)
    population[0] = np.asarray(to_vector(EngineParams()))
    if size > 1:
        population[1:] = rng.uniform(
            _LOWERS, _UPPERS, size=(size - 1, len(GENE_SPECS))
        )
    return population


def _tournament(
    rng: np.random.Generator, fitnesses: np.ndarray, k: int
) -> int:
    """Index of the fittest among k uniformly drawn contestants."""
    contestants = rng.integers(0, fitnesses.size, size=k)
    return int(contestants[np.argmin(fitnesses[contestants])])


def _crossover(
    rng: np.random.Generator, a: np.ndarray, b: np.ndarray, rate: float
) -> tuple[np.ndarray, np.ndarray]:
    """Uniform crossover with probability ``rate``, else parents pass through."""
    if rng.random() >= rate:
        return a.copy(), b.copy()
    mask = rng.random(a.size) < 0.5
    child_a = np.where(mask, a, b)
    child_b = np.where(mask, b, a)
    return child_a, child_b


def _mutate(
    rng: np.random.Generator, vector: np.ndarray, rate: float, scale: float
) -> np.ndarray:
    """Per-gene gaussian perturbation scaled to bounds width, clipped in-place."""
    mutated = vector.copy()
    mask = rng.random(vector.size) < rate
    if mask.any():
        noise = rng.standard_normal(int(mask.sum())) * scale * _WIDTHS[mask]
        mutated[mask] = mutated[mask] + noise
    return np.clip(mutated, _LOWERS, _UPPERS)


# ── The calibrator ───────────────────────────────────────────────────────────

def calibrate(
    real_prices: Sequence[float],
    *,
    config: GAConfig | None = None,
    ga_seed: int = 42,
    engine_seed: int = HOLDOUT_SEED_OFFSET,
    structure: EngineStructure | None = None,
    on_generation: Callable[[GenerationRecord], None] | None = None,
) -> CalibrationResult:
    """Run the GA against ``real_prices`` (calibration window A).

    Deterministic: identical ``(real_prices, config, ga_seed, engine_seed,
    structure)`` produce an identical result. ``on_generation`` fires once per
    generation with the record that also lands in the returned result — the
    caller-side seam for jsonl streaming (§2); the package itself does no I/O.
    """
    config = config or GAConfig()
    real_report = compute_stylized_facts(
        prices=[float(p) for p in real_prices], label="real-calibration"
    )
    seeds = [engine_seed + k for k in range(config.replications)]
    rng = np.random.Generator(np.random.PCG64(ga_seed))

    population = _initial_population(rng, config.population_size)
    cache: dict[tuple[float, ...], ThetaEvaluation] = {}
    engine_runs = 0

    def _evaluate(vector: np.ndarray) -> ThetaEvaluation:
        nonlocal engine_runs
        key = tuple(round(float(g), 12) for g in vector)
        hit = cache.get(key)
        if hit is not None:
            return hit
        evaluation = evaluate_theta(
            from_vector(vector.tolist()),
            real_report,
            seeds=seeds,
            steps=config.steps,
            structure=structure,
        )
        cache[key] = evaluation
        engine_runs += config.replications
        return evaluation

    default_fitness = _evaluate(population[0]).fitness  # warm-start row (D6)

    records: list[GenerationRecord] = []
    best_vector = population[0].copy()
    best_fitness = default_fitness

    for generation in range(config.generations):
        started = time.perf_counter()
        fitnesses = np.asarray([_evaluate(individual).fitness for individual in population])
        order = np.argsort(fitnesses, kind="stable")

        if fitnesses[order[0]] < best_fitness:
            best_fitness = float(fitnesses[order[0]])
            best_vector = population[order[0]].copy()

        record = GenerationRecord(
            generation=generation,
            best_fitness=float(fitnesses[order[0]]),
            mean_fitness=float(fitnesses.mean()),
            worst_fitness=float(fitnesses[order[-1]]),
            best_params=from_vector(population[order[0]].tolist()),
            evaluations=engine_runs,
            elapsed_ms=(time.perf_counter() - started) * 1000.0,
        )
        records.append(record)
        if on_generation is not None:
            on_generation(record)

        if generation == config.generations - 1:
            break

        # Elites copy unchanged (D4); the rest come from tournament →
        # crossover → mutation on the current generation's fitnesses.
        next_population: list[np.ndarray] = [
            population[order[i]].copy() for i in range(config.elite_count)
        ]
        while len(next_population) < config.population_size:
            parent_a = population[_tournament(rng, fitnesses, config.tournament_k)]
            parent_b = population[_tournament(rng, fitnesses, config.tournament_k)]
            child_a, child_b = _crossover(rng, parent_a, parent_b, config.crossover_rate)
            next_population.append(
                _mutate(rng, child_a, config.mutation_rate, config.mutation_scale)
            )
            if len(next_population) < config.population_size:
                next_population.append(
                    _mutate(rng, child_b, config.mutation_rate, config.mutation_scale)
                )
        population = np.vstack(next_population)

    return CalibrationResult(
        config=config,
        ga_seed=ga_seed,
        engine_seed=engine_seed,
        generations=records,
        best_params=from_vector(best_vector.tolist()),
        best_fitness=best_fitness,
        default_fitness=default_fitness,
    )


# ── Walk-forward gate (D1/D2) ────────────────────────────────────────────────

def walk_forward_check(
    candidate: EngineParams,
    baseline: EngineParams,
    window_a: Sequence[float],
    window_b: Sequence[float],
    *,
    holdout_seed_base: int,
    in_sample_seeds: Sequence[int],
    steps: int | None = None,
    structure: EngineStructure | None = None,
) -> WalkForwardReport:
    """Score candidate vs baseline on both windows; fresh seeds out-of-sample.

    The engine runs keep the same step count in both scorings — only the real
    reference changes — so the gate isolates "does θ's fingerprint match the
    *future* window" from series-length effects.
    """
    real_a = compute_stylized_facts(
        prices=[float(p) for p in window_a], label="real-window-a"
    )
    real_b = compute_stylized_facts(
        prices=[float(p) for p in window_b], label="real-window-b"
    )
    holdout_seeds = [holdout_seed_base + k for k in range(len(in_sample_seeds))]

    calibrated_in = evaluate_theta(
        candidate, real_a, seeds=in_sample_seeds, steps=steps, structure=structure
    )
    default_in = evaluate_theta(
        baseline, real_a, seeds=in_sample_seeds, steps=steps, structure=structure
    )
    calibrated_out = evaluate_theta(
        candidate, real_b, seeds=holdout_seeds, steps=steps, structure=structure
    )
    default_out = evaluate_theta(
        baseline, real_b, seeds=holdout_seeds, steps=steps, structure=structure
    )

    return WalkForwardReport(
        holdout_seed_base=holdout_seed_base,
        calibrated_in_sample=calibrated_in,
        default_in_sample=default_in,
        calibrated_out_of_sample=calibrated_out,
        default_out_of_sample=default_out,
        beats_default_out_of_sample=calibrated_out.fitness < default_out.fitness,
    )


# ── Gene deltas (dashboard table) ────────────────────────────────────────────

def gene_deltas(
    calibrated: EngineParams, baseline: EngineParams | None = None
) -> list[GeneDelta]:
    """Per-gene move from ``baseline`` (default: tuned θ) to ``calibrated``."""
    baseline = baseline or EngineParams()
    baseline_vector = to_vector(baseline)
    calibrated_vector = to_vector(calibrated)

    deltas: list[GeneDelta] = []
    for spec, base_value, cal_value in zip(
        GENE_SPECS, baseline_vector, calibrated_vector
    ):
        delta = cal_value - base_value
        deltas.append(
            GeneDelta(
                name=spec.name,
                default=base_value,
                calibrated=cal_value,
                delta=delta,
                pct_change=(delta / abs(base_value) * 100.0) if base_value != 0 else None,
            )
        )
    return deltas
