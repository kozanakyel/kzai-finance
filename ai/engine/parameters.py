"""θ — the population engine's parameter schema (plan 006, D2).

Two models with a hard split:

* :class:`EngineParams` — the **genes**: every field the M3 genetic calibrator
  may search over. Bounded, defaults seeded from ``DEFAULT_PERSONALITY_PROFILES``
  where a source exists.
* :class:`EngineStructure` — **structural** configuration the GA must never
  touch: agent count, step count, state intensities, safety clamps.

``GENE_SPECS`` + :func:`to_vector` / :func:`from_vector` define the flat
chromosome the GA operates on. That contract is pinned by
``tests/unit_tests/engine/test_parameters.py`` — the chromosome cannot grow,
shrink, or reorder without a failing test forcing the change to be deliberate.

Bounds live in module-level constants so the pydantic validators and the
``GeneSpec`` registry can never drift apart.
"""
from __future__ import annotations

from enum import Enum
from typing import Sequence

from pydantic import BaseModel, Field, field_validator, model_validator

from ai.config.simulation_config import DEFAULT_PERSONALITY_PROFILES
from ai.schemas.simulation.personality import FinancialPersonalityType


class AgentState(str, Enum):
    """Shared behavioral state space — one topology for all archetypes (D3)."""

    WATCHING = "watching"
    ACCUMULATING = "accumulating"
    FOMO_BUYING = "fomo_buying"
    HOLDING = "holding"
    EXITING = "exiting"
    PANIC_SELLING = "panic_selling"


# Index-stable orders. The GA chromosome and every numpy array in the engine
# use these positions; a test asserts ARCHETYPE_ORDER matches the order of
# DEFAULT_PERSONALITY_PROFILES so the two sources cannot silently diverge.
STATE_ORDER: tuple[AgentState, ...] = (
    AgentState.WATCHING,
    AgentState.ACCUMULATING,
    AgentState.FOMO_BUYING,
    AgentState.HOLDING,
    AgentState.EXITING,
    AgentState.PANIC_SELLING,
)

ARCHETYPE_ORDER: tuple[FinancialPersonalityType, ...] = (
    FinancialPersonalityType.FOMO_TRADER,
    FinancialPersonalityType.METHODICAL_INVESTOR,
    FinancialPersonalityType.WHALE_ACCUMULATOR,
    FinancialPersonalityType.CAUTIOUS_INVESTOR,
    FinancialPersonalityType.SPECULATOR,
    FinancialPersonalityType.PANIC_SELLER,
)

N_ARCHETYPES = len(ARCHETYPE_ORDER)
N_STATES = len(STATE_ORDER)

# ── Gene bounds (single source of truth for Field checks and GENE_SPECS) ─────

SHARE_BOUNDS = (0.005, 0.6)
MEMORY_BOUNDS = (2, 60)
A_UP_BOUNDS = (0.001, 0.5)
A_DOWN_BOUNDS = (0.001, 0.8)
NOISE_SIGMA_BOUNDS = (0.0, 0.05)
HERDING_THRESHOLD_BOUNDS = (0.05, 0.9)
IMITATION_STRENGTH_BOUNDS = (0.0, 1.0)
TREND_BETA_BOUNDS = (0.5, 30.0)
PARETO_ALPHA_BOUNDS = (1.1, 3.0)
ACTIVE_FRACTION_BOUNDS = (0.1, 1.0)
EPS_BOUNDS = (-0.3, 0.3)
ACTIVITY_COUPLING_BOUNDS = (0.0, 2.0)

# Realism-tuned (plan 006 §8): long memories keep the crowd trend — and with it
# the activity/volatility regime — alive across tens of bars, which is what
# makes the abs-return ACF positive out to lag 20. Rank order preserved from
# the original narrative: panic reacts fastest, FOMO next, whales/methodical
# fade the longest window.
_DEFAULT_MEMORY_WINDOWS = (30, 60, 60, 60, 45, 20)


def _default_population_shares() -> list[float]:
    return [p.population_share for p in DEFAULT_PERSONALITY_PROFILES]


def _default_capital_shares() -> list[float]:
    return [p.capital_share for p in DEFAULT_PERSONALITY_PROFILES]


class EngineStructure(BaseModel):
    """Fixed, non-calibratable engine configuration. Never part of θ."""

    n_agents: int = Field(default=384, ge=N_ARCHETYPES, le=100_000)
    steps: int = Field(default=400, ge=2, le=100_000)
    initial_price: float = Field(default=100.0, gt=0.0)

    # Demand/supply intensity per active state (D5). HOLD/WATCH contribute 0.
    intensity_accumulating: float = Field(default=0.5, ge=0.0, le=1.0)
    intensity_fomo: float = Field(default=1.0, ge=0.0, le=1.0)
    intensity_exiting: float = Field(default=0.5, ge=0.0, le=1.0)
    intensity_panic: float = Field(default=1.0, ge=0.0, le=1.0)

    # Safety clamps — a single step can never move price more than this, and
    # price can never fall below this fraction of its starting value.
    max_step_impact: float = Field(default=0.5, gt=0.0, le=1.0)
    price_floor_ratio: float = Field(default=1e-6, gt=0.0, le=1.0)


class EngineParams(BaseModel):
    """The θ chromosome — every field here is a gene the M3 GA may calibrate.

    Archetype-indexed lists follow ``ARCHETYPE_ORDER``. Share lists are
    renormalized to sum to 1.0 (the GA mutates genes independently; the model
    self-repairs to the simplex, preserving ratios). Renormalization may push a
    single share past its per-gene upper bound — that bound is a *search* bound
    for the GA, not a physical constraint, so the repaired value stands.
    """

    population_shares: list[float] = Field(default_factory=_default_population_shares)
    capital_shares: list[float] = Field(default_factory=_default_capital_shares)
    memory_windows: list[int] = Field(default_factory=lambda: list(_DEFAULT_MEMORY_WINDOWS))

    # Scalar defaults are the realism-tuned θ that meets the plan 006 exit
    # criterion (kurtosis > 0, abs-ACF > 0 at lags 1/5/10/20 — verified on four
    # independent 10-replication seed sets). Several sit on their gene bounds
    # (trend_beta, eps_*, herding_threshold): hand-tuning pushed them there,
    # and the M3 GA inherits the same pinned search bounds.
    a_up: float = Field(default=0.35, ge=A_UP_BOUNDS[0], le=A_UP_BOUNDS[1])
    a_down: float = Field(default=0.65, ge=A_DOWN_BOUNDS[0], le=A_DOWN_BOUNDS[1])
    noise_sigma: float = Field(
        default=0.012, ge=NOISE_SIGMA_BOUNDS[0], le=NOISE_SIGMA_BOUNDS[1]
    )
    herding_threshold: float = Field(
        default=0.05, ge=HERDING_THRESHOLD_BOUNDS[0], le=HERDING_THRESHOLD_BOUNDS[1]
    )
    imitation_strength: float = Field(
        default=0.90, ge=IMITATION_STRENGTH_BOUNDS[0], le=IMITATION_STRENGTH_BOUNDS[1]
    )
    trend_beta: float = Field(
        default=30.0, ge=TREND_BETA_BOUNDS[0], le=TREND_BETA_BOUNDS[1]
    )
    pareto_alpha: float = Field(
        default=1.2, ge=PARETO_ALPHA_BOUNDS[0], le=PARETO_ALPHA_BOUNDS[1]
    )
    base_active_fraction: float = Field(
        default=0.45, ge=ACTIVE_FRACTION_BOUNDS[0], le=ACTIVE_FRACTION_BOUNDS[1]
    )
    eps_entry: float = Field(default=-0.3, ge=EPS_BOUNDS[0], le=EPS_BOUNDS[1])
    eps_exit: float = Field(default=-0.3, ge=EPS_BOUNDS[0], le=EPS_BOUNDS[1])
    activity_trend_coupling: float = Field(
        default=2.0, ge=ACTIVITY_COUPLING_BOUNDS[0], le=ACTIVITY_COUPLING_BOUNDS[1]
    )

    @field_validator("population_shares", "capital_shares")
    @classmethod
    def _check_share_list(cls, value: list[float]) -> list[float]:
        if len(value) != N_ARCHETYPES:
            raise ValueError(f"expected {N_ARCHETYPES} shares, got {len(value)}")
        low, high = SHARE_BOUNDS
        for share in value:
            if not (low <= share <= high):
                raise ValueError(f"share {share} outside gene bounds [{low}, {high}]")
        return value

    @field_validator("memory_windows")
    @classmethod
    def _check_memory_windows(cls, value: list[int]) -> list[int]:
        if len(value) != N_ARCHETYPES:
            raise ValueError(f"expected {N_ARCHETYPES} memory windows, got {len(value)}")
        low, high = MEMORY_BOUNDS
        for window in value:
            if not (low <= window <= high):
                raise ValueError(f"memory window {window} outside [{low}, {high}]")
        return value

    @model_validator(mode="after")
    def _renormalize_shares(self) -> "EngineParams":
        for field in ("population_shares", "capital_shares"):
            shares = getattr(self, field)
            total = sum(shares)
            if total <= 0:  # unreachable through Field bounds; belt and braces
                raise ValueError(f"{field} sums to {total}")
            if abs(total - 1.0) > 1e-6:
                object.__setattr__(
                    self, field, [share / total for share in shares]
                )
        return self


# ── Chromosome registry (the M3 GA contract) ─────────────────────────────────

class GeneSpec(BaseModel):
    """One gene's position and bounds in the flat chromosome."""

    name: str
    index: int
    lower: float
    upper: float
    integer: bool = False


def _build_gene_specs() -> tuple[GeneSpec, ...]:
    specs: list[GeneSpec] = []

    def add(name: str, bounds: tuple[float, float], integer: bool = False) -> None:
        specs.append(
            GeneSpec(
                name=name,
                index=len(specs),
                lower=float(bounds[0]),
                upper=float(bounds[1]),
                integer=integer,
            )
        )

    for archetype in ARCHETYPE_ORDER:
        add(f"population_share:{archetype.value}", SHARE_BOUNDS)
    for archetype in ARCHETYPE_ORDER:
        add(f"capital_share:{archetype.value}", SHARE_BOUNDS)
    for archetype in ARCHETYPE_ORDER:
        add(f"memory_window:{archetype.value}", MEMORY_BOUNDS, integer=True)

    add("a_up", A_UP_BOUNDS)
    add("a_down", A_DOWN_BOUNDS)
    add("noise_sigma", NOISE_SIGMA_BOUNDS)
    add("herding_threshold", HERDING_THRESHOLD_BOUNDS)
    add("imitation_strength", IMITATION_STRENGTH_BOUNDS)
    add("trend_beta", TREND_BETA_BOUNDS)
    add("pareto_alpha", PARETO_ALPHA_BOUNDS)
    add("base_active_fraction", ACTIVE_FRACTION_BOUNDS)
    add("eps_entry", EPS_BOUNDS)
    add("eps_exit", EPS_BOUNDS)
    add("activity_trend_coupling", ACTIVITY_COUPLING_BOUNDS)

    return tuple(specs)


GENE_SPECS: tuple[GeneSpec, ...] = _build_gene_specs()

_SCALAR_GENES: tuple[str, ...] = (
    "a_up",
    "a_down",
    "noise_sigma",
    "herding_threshold",
    "imitation_strength",
    "trend_beta",
    "pareto_alpha",
    "base_active_fraction",
    "eps_entry",
    "eps_exit",
    "activity_trend_coupling",
)


def to_vector(params: EngineParams) -> list[float]:
    """Flatten θ into the chromosome, in ``GENE_SPECS`` order."""
    vector: list[float] = []
    vector.extend(params.population_shares)
    vector.extend(params.capital_shares)
    vector.extend(float(w) for w in params.memory_windows)
    vector.extend(getattr(params, name) for name in _SCALAR_GENES)
    if len(vector) != len(GENE_SPECS):  # pragma: no cover — pinned by test
        raise RuntimeError("to_vector out of sync with GENE_SPECS")
    return vector


def _project_share_block(values: Sequence[float], lo: float, hi: float) -> list[float]:
    """Scale a share block to sum 1.0 while keeping every share in [lo, hi].

    Plain proportional renormalization (the model validator) can push a small
    share *below* ``lo`` when the block sums to more than 1 — producing an
    ``EngineParams`` that fails its own field validator on a JSON round-trip
    (the plan 009 ``theta.json`` bug). Pin violators to their bound and
    rescale the rest until stable. Feasible because ``n·lo ≤ 1 ≤ n·hi``.
    """
    n = len(values)
    shares = [float(v) for v in values]
    pinned: dict[int, float] = {}
    for _ in range(n):
        free = [i for i in range(n) if i not in pinned]
        if not free:
            break
        remaining = 1.0 - sum(pinned.values())
        free_sum = sum(shares[i] for i in free)
        if free_sum <= 0.0:  # pragma: no cover — lo > 0 makes this unreachable
            for i in free:
                shares[i] = remaining / len(free)
        else:
            scale = remaining / free_sum
            for i in free:
                shares[i] = shares[i] * scale
        violated = False
        for i in free:
            if shares[i] < lo:
                pinned[i] = lo
                violated = True
            elif shares[i] > hi:
                pinned[i] = hi
                violated = True
        if not violated:
            break
    return [pinned.get(i, shares[i]) for i in range(n)]


def from_vector(vector: Sequence[float]) -> EngineParams:
    """Rebuild θ from a chromosome, clipping every gene to its bounds.

    The GA mutates and crosses over freely; this is where its raw output is
    made valid — out-of-bounds genes clip, integer genes round, and share
    blocks are projected onto the bounded simplex (sum 1.0 *and* within the
    gene bounds), so the result always survives a JSON round-trip through
    its own validators.
    """
    if len(vector) != len(GENE_SPECS):
        raise ValueError(f"expected {len(GENE_SPECS)} genes, got {len(vector)}")

    clipped: list[float] = []
    for spec, raw in zip(GENE_SPECS, vector):
        value = min(max(float(raw), spec.lower), spec.upper)
        if spec.integer:
            value = float(round(value))
        clipped.append(value)

    n = N_ARCHETYPES
    scalars = clipped[3 * n:]
    return EngineParams(
        population_shares=_project_share_block(clipped[0:n], *SHARE_BOUNDS),
        capital_shares=_project_share_block(clipped[n:2 * n], *SHARE_BOUNDS),
        memory_windows=[int(w) for w in clipped[2 * n:3 * n]],
        **dict(zip(_SCALAR_GENES, scalars)),
    )
