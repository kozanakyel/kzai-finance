"""Numeric population engine — the M2 market simulator (plan 006).

Six archetype cohorts of representative agents move through a shared
behavioral state machine; their capital-weighted excess demand drives an
asymmetric price-impact update. Pure numpy, zero LLM, fully seeded.

Design decisions (plan 006):

* **D3** — the six per-archetype transition matrices are *generated*: one base
  template (the named ``BASE_*`` constants below) × multipliers from the
  archetype's already-shipped profile traits × the trend/herding signals,
  rows renormalized. All behavioral variation is attributable to θ's genes
  plus those four traits — never 216 free numbers.
* **D4 / §2** — representative agents with per-agent Pareto capital, not
  state-fraction vectors: a whale-sized agent flipping state *is* the demand
  shock that makes fat tails; averaged into a fraction it would vanish.
* **D5** — ``impact = a_up·e`` if ``e ≥ 0`` else ``a_down·e``; noise is
  proportional (``p·σ·z``) so behavior is invariant to ``initial_price``.
* **D6** — numpy never escapes this module: public DTOs carry python floats
  (``.tolist()`` at the boundary) so results are JSON-safe for the app.

The realism *exit criterion* (excess kurtosis > 0, positive abs-return ACF at
lags 1–20) is reported by ``main.py engine-realism`` — deliberately never
asserted in a unit test, so an honest negative result cannot be silenced by
deleting a test.
"""
from __future__ import annotations

import time
from typing import Sequence

import numpy as np
from pydantic import BaseModel, Field

from ai.config.simulation_config import DEFAULT_PERSONALITY_PROFILES
from ai.engine.parameters import (
    ARCHETYPE_ORDER,
    N_ARCHETYPES,
    N_STATES,
    STATE_ORDER,
    AgentState,
    EngineParams,
    EngineStructure,
)
from core.analytics import (
    DistanceResult,
    StylizedFactsReport,
    compute_stylized_facts,
    herding_direction,
    herding_intensity,
    stylized_facts_distance,
)

# ── State indices ────────────────────────────────────────────────────────────

_WATCHING = STATE_ORDER.index(AgentState.WATCHING)
_ACCUMULATING = STATE_ORDER.index(AgentState.ACCUMULATING)
_FOMO = STATE_ORDER.index(AgentState.FOMO_BUYING)
_HOLDING = STATE_ORDER.index(AgentState.HOLDING)
_EXITING = STATE_ORDER.index(AgentState.EXITING)
_PANIC = STATE_ORDER.index(AgentState.PANIC_SELLING)

_NEUTRAL_STATES = (_WATCHING, _HOLDING)

# ── Base transition template (D3) — the only hand-written dynamics numbers ───
#
# Off-diagonal per-step base probabilities before trait/signal modulation;
# each row's diagonal absorbs the remainder. Values are calm-market rates:
# in a flat regime most agents stay put, a trickle rotates through
# watch → accumulate → hold → exit → watch, and almost nobody panics.

BASE_WATCH_TO_ACCUM = 0.10
BASE_WATCH_TO_FOMO = 0.02
BASE_ACCUM_TO_FOMO = 0.05
BASE_ACCUM_TO_HOLD = 0.30
BASE_ACCUM_TO_WATCH = 0.05
BASE_FOMO_TO_HOLD = 0.40
BASE_FOMO_TO_EXIT = 0.10
BASE_HOLD_TO_ACCUM = 0.04
BASE_HOLD_TO_EXIT = 0.06
BASE_EXIT_TO_PANIC = 0.03
BASE_EXIT_TO_HOLD = 0.10
BASE_EXIT_TO_WATCH = 0.30
BASE_PANIC_TO_EXIT = 0.10
BASE_PANIC_TO_WATCH = 0.50


def _base_template() -> np.ndarray:
    """The shared 6×6 off-diagonal template; diagonals filled at build time."""
    base = np.zeros((N_STATES, N_STATES))
    base[_WATCHING, _ACCUMULATING] = BASE_WATCH_TO_ACCUM
    base[_WATCHING, _FOMO] = BASE_WATCH_TO_FOMO
    base[_ACCUMULATING, _FOMO] = BASE_ACCUM_TO_FOMO
    base[_ACCUMULATING, _HOLDING] = BASE_ACCUM_TO_HOLD
    base[_ACCUMULATING, _WATCHING] = BASE_ACCUM_TO_WATCH
    base[_FOMO, _HOLDING] = BASE_FOMO_TO_HOLD
    base[_FOMO, _EXITING] = BASE_FOMO_TO_EXIT
    base[_HOLDING, _ACCUMULATING] = BASE_HOLD_TO_ACCUM
    base[_HOLDING, _EXITING] = BASE_HOLD_TO_EXIT
    base[_EXITING, _PANIC] = BASE_EXIT_TO_PANIC
    base[_EXITING, _HOLDING] = BASE_EXIT_TO_HOLD
    base[_EXITING, _WATCHING] = BASE_EXIT_TO_WATCH
    base[_PANIC, _EXITING] = BASE_PANIC_TO_EXIT
    base[_PANIC, _WATCHING] = BASE_PANIC_TO_WATCH
    return base


_BASE_TEMPLATE = _base_template()

# Archetype traits in ARCHETYPE_ORDER — the already-shipped behavioral surface
# the matrices are generated from (never re-tuned here; they are Phase 2's).
_TRAITS = {p.type: p for p in DEFAULT_PERSONALITY_PROFILES}
_RISK_TOLERANCE = np.array([_TRAITS[a].risk_tolerance for a in ARCHETYPE_ORDER])
_SENTIMENT_SENS = np.array([_TRAITS[a].sentiment_sensitivity for a in ARCHETYPE_ORDER])
_RESPONSIVENESS = np.array(
    [
        (
            _TRAITS[a].news_sensitivity
            + _TRAITS[a].technical_sensitivity
            + _TRAITS[a].sentiment_sensitivity
        )
        / 3.0
        for a in ARCHETYPE_ORDER
    ]
)


# ── Transition matrices (D3 + D4) ────────────────────────────────────────────

def build_transition_matrices(
    params: EngineParams,
    trends: np.ndarray,
    herding: float,
) -> np.ndarray:
    """Generate the six per-archetype row-stochastic matrices for one step.

    ``trends`` — per-archetype clipped trend signal g_i ∈ [−1, 1] (positive =
    the cohort's memory window says price is rising). ``herding`` — last
    step's capital-weighted herding direction h ∈ [−1, 1].

    Returns shape ``(N_ARCHETYPES, N_STATES, N_STATES)``; every row sums to 1.
    """
    g = np.clip(np.asarray(trends, dtype=float), -1.0, 1.0)
    h = float(np.clip(herding, -1.0, 1.0))

    matrices = np.repeat(_BASE_TEMPLATE[None, :, :], N_ARCHETYPES, axis=0)

    g_up = np.maximum(g, 0.0)
    g_down = np.maximum(-g, 0.0)

    # Regime gating (D4): positive trend amplifies buy-side cells through the
    # cohort's responsiveness, negative trend the sell-side cells.
    matrices[:, _WATCHING, _ACCUMULATING] *= (1.0 + params.eps_entry) * (
        1.0 + _RESPONSIVENESS * g_up
    )
    matrices[:, _WATCHING, _FOMO] *= 1.0 + _RESPONSIVENESS * g_up * 2.0
    matrices[:, _ACCUMULATING, _FOMO] *= 1.0 + _RISK_TOLERANCE * max(h, 0.0)
    matrices[:, _HOLDING, _EXITING] *= (1.0 + params.eps_exit) * (
        1.0 + _RESPONSIVENESS * g_down
    )
    matrices[:, _EXITING, _PANIC] *= (
        1.0 + _RISK_TOLERANCE * _SENTIMENT_SENS * g_down * 2.0
    )

    # Imitation channel (D4, the key realism lever): past the threshold,
    # neutral-state agents jump toward the majority side with a probability
    # scaled by how far past the threshold the crowd is.
    tau = params.herding_threshold
    if abs(h) > tau:
        pressure = (abs(h) - tau) / (1.0 - tau)
        p_imitate = params.imitation_strength * _SENTIMENT_SENS * pressure
        target = _ACCUMULATING if h > 0 else _EXITING
        for neutral in _NEUTRAL_STATES:
            matrices[:, neutral, target] += p_imitate

    # Renormalize: zero the diagonal, cap off-diagonal mass at 1, absorb the
    # remainder into the diagonal — every row a proper distribution again.
    idx = np.arange(N_STATES)
    matrices[:, idx, idx] = 0.0
    off_diagonal = matrices.sum(axis=2, keepdims=True)
    scale = np.maximum(off_diagonal, 1.0)
    matrices /= scale
    matrices[:, idx, idx] = 1.0 - matrices.sum(axis=2)[:, idx]
    # Guard against floating-point residue turning a diagonal slightly negative.
    np.clip(matrices, 0.0, 1.0, out=matrices)
    matrices /= matrices.sum(axis=2, keepdims=True)
    return matrices


# ── Population sampling (§2 + D5) ────────────────────────────────────────────

def sample_population(
    params: EngineParams,
    structure: EngineStructure,
    rng: np.random.Generator,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Draw the agent arrays for one run: (archetype, state, capital).

    Per-archetype counts follow ``population_shares`` (min 1 agent each);
    capital is Pareto(α)-distributed *within* an archetype and rescaled so the
    archetype's total equals its ``capital_shares`` gene exactly — the GA's
    share genes stay exact, α controls only within-cohort concentration.
    """
    counts = [
        max(1, round(share * structure.n_agents)) for share in params.population_shares
    ]

    archetype = np.concatenate(
        [np.full(count, i, dtype=np.int8) for i, count in enumerate(counts)]
    )
    n_total = archetype.size

    # Everyone starts neutral: half watching, half holding, per cohort.
    state = np.where(
        rng.random(n_total) < 0.5, _WATCHING, _HOLDING
    ).astype(np.int8)

    capital = np.empty(n_total, dtype=np.float64)
    offset = 0
    for i, count in enumerate(counts):
        draws = 1.0 + rng.pareto(params.pareto_alpha, count)
        capital[offset:offset + count] = draws * (
            params.capital_shares[i] / draws.sum()
        )
        offset += count
    return archetype, state, capital


def price_impact(params: EngineParams, structure: EngineStructure, e: float) -> float:
    """Asymmetric impact of excess demand ``e ∈ [−1, 1]`` on one step (D5).

    ``a_down > a_up`` (the defaults) makes crashes steeper than rallies —
    the asymmetry the left fat tail (``hill_left``) measures on real markets.
    """
    raw = params.a_up * e if e >= 0 else params.a_down * e
    return float(np.clip(raw, -structure.max_step_impact, structure.max_step_impact))


# ── Result DTOs (D6 — python floats only) ────────────────────────────────────

class EngineRunResult(BaseModel):
    """One seeded engine run. JSON-safe: every number is a python float."""

    seed: int
    steps: int
    prices: list[float]                    # len steps + 1
    log_returns: list[float]               # len steps
    herding_direction: list[float]         # len steps
    herding_intensity: list[float]         # len steps
    excess_demand: list[float]             # len steps
    state_fractions: list[list[float]]     # [steps][N_STATES], capital-weighted
    elapsed_ms: float


class RealismReport(BaseModel):
    """Engine replications scored against a real price series (D6)."""

    model_reports: list[StylizedFactsReport]
    real_report: StylizedFactsReport
    distances: list[DistanceResult]
    mean_distance: float
    mean_excess_kurtosis: float | None = None
    mean_acf_abs: dict[int, float | None] = Field(default_factory=dict)


# ── The engine ───────────────────────────────────────────────────────────────

def run(
    params: EngineParams,
    *,
    seed: int,
    steps: int | None = None,
    structure: EngineStructure | None = None,
) -> EngineRunResult:
    """One seeded engine run — deterministic for a given (params, structure, seed)."""
    started = time.perf_counter()
    structure = structure or EngineStructure()
    n_steps = steps if steps is not None else structure.steps

    rng = np.random.Generator(np.random.PCG64(seed))
    archetype, state, capital = sample_population(params, structure, rng)
    total_capital = float(capital.sum())

    # Per-agent demand/supply intensity lookup by state (D5).
    buy_intensity = np.zeros(N_STATES)
    buy_intensity[_ACCUMULATING] = structure.intensity_accumulating
    buy_intensity[_FOMO] = structure.intensity_fomo
    sell_intensity = np.zeros(N_STATES)
    sell_intensity[_EXITING] = structure.intensity_exiting
    sell_intensity[_PANIC] = structure.intensity_panic

    # Per-archetype EWMA of simulated log returns (D4): λ_i = 2/(m_i + 1).
    lambdas = 2.0 / (np.asarray(params.memory_windows, dtype=float) + 1.0)
    ewma = np.zeros(N_ARCHETYPES)
    pop_weights = np.asarray(params.population_shares, dtype=float)

    price = structure.initial_price
    price_floor = structure.initial_price * structure.price_floor_ratio

    prices = [price]
    log_returns_out: list[float] = []
    herding_dir_out: list[float] = []
    herding_int_out: list[float] = []
    excess_out: list[float] = []
    fractions_out: list[list[float]] = []

    h_prev = 0.0
    per_archetype_masks = [archetype == i for i in range(N_ARCHETYPES)]

    for _ in range(n_steps):
        trends = np.clip(params.trend_beta * ewma, -1.0, 1.0)
        matrices = build_transition_matrices(params, trends, h_prev)

        # Per-agent multinomial transition — the finite-size noise source (§2).
        draws = rng.random(state.size)
        new_state = np.empty_like(state)
        for i, mask in enumerate(per_archetype_masks):
            rows = matrices[i, state[mask], :]
            new_state[mask] = (rows.cumsum(axis=1) > draws[mask][:, None]).argmax(axis=1)
        state = new_state.astype(np.int8)

        # Dynamic market fraction (D5): activity grows with the crowd's trend.
        g_global = float(np.clip((pop_weights * trends).sum(), -1.0, 1.0))
        active = float(
            np.clip(
                params.base_active_fraction
                * (1.0 + params.activity_trend_coupling * abs(g_global)),
                0.0,
                1.0,
            )
        )

        demand = active * float((capital * buy_intensity[state]).sum())
        supply = active * float((capital * sell_intensity[state]).sum())
        e = (demand - supply) / total_capital

        impact = price_impact(params, structure, e)
        noise = params.noise_sigma * float(rng.standard_normal())
        new_price = max(price * (1.0 + impact) + price * noise, price_floor)

        r = float(np.log(new_price / price))
        price = new_price
        ewma = (1.0 - lambdas) * ewma + lambdas * r

        active_capital = total_capital * active
        h_dir = herding_direction(demand, supply, active_capital)
        h_int = herding_intensity(demand, supply, active_capital)
        h_prev = h_dir if h_dir is not None else 0.0

        capital_by_state = [
            float(capital[state == s].sum()) / total_capital for s in range(N_STATES)
        ]

        prices.append(price)
        log_returns_out.append(r)
        herding_dir_out.append(h_prev)
        herding_int_out.append(h_int if h_int is not None else 0.0)
        excess_out.append(float(e))
        fractions_out.append(capital_by_state)

    if not np.all(np.isfinite(prices)):  # pragma: no cover — clamps prevent it
        raise ArithmeticError("engine produced a non-finite price")

    return EngineRunResult(
        seed=seed,
        steps=n_steps,
        prices=[float(p) for p in prices],
        log_returns=log_returns_out,
        herding_direction=herding_dir_out,
        herding_intensity=herding_int_out,
        excess_demand=excess_out,
        state_fractions=fractions_out,
        elapsed_ms=(time.perf_counter() - started) * 1000.0,
    )


def replicate(
    params: EngineParams,
    *,
    seeds: Sequence[int],
    steps: int | None = None,
    structure: EngineStructure | None = None,
) -> list[EngineRunResult]:
    """Independent replications — the M3 GA's per-θ evaluation call (§7)."""
    return [
        run(params, seed=seed, steps=steps, structure=structure) for seed in seeds
    ]


# ── Realism bridge to core.analytics (D6/D7) ─────────────────────────────────

_ACF_LAGS = (1, 5, 10, 20)


def realism(
    results: EngineRunResult | Sequence[EngineRunResult],
    real_prices: list[float],
) -> RealismReport:
    """Score engine output against a real price series.

    Uses ``core.analytics`` unchanged (D7 — no numpy mirror): one
    ``StylizedFactsReport`` per replication, one for the real series, and the
    WS1 distance per replication. Means skip ``None`` metrics — never invented.
    """
    runs = [results] if isinstance(results, EngineRunResult) else list(results)
    if not runs:
        raise ValueError("realism() needs at least one EngineRunResult")

    model_reports = [
        compute_stylized_facts(prices=r.prices, label=f"engine-seed-{r.seed}")
        for r in runs
    ]
    real_report = compute_stylized_facts(prices=real_prices, label="real")
    distances = [stylized_facts_distance(m, real_report) for m in model_reports]

    def _mean(values: list[float | None]) -> float | None:
        present = [v for v in values if v is not None]
        return sum(present) / len(present) if present else None

    return RealismReport(
        model_reports=model_reports,
        real_report=real_report,
        distances=distances,
        mean_distance=sum(d.distance for d in distances) / len(distances),
        mean_excess_kurtosis=_mean([m.excess_kurtosis for m in model_reports]),
        mean_acf_abs={
            lag: _mean([getattr(m, f"acf_abs_{lag}") for m in model_reports])
            for lag in _ACF_LAGS
        },
    )
