"""Derive an honest directional forecast from replicated engine runs (plan 010).

Pure math over ``EngineRunResult`` DTOs — zero I/O, zero LLM, zero network, and no
import of ``ai.ml``: the UP/DOWN band edge (``threshold_pct``) is passed in by the
caller so ``FeatureEngineer.DIRECTION_THRESHOLD`` stays the single source of truth
without this package growing a heavy dependency.

**One engine step ≈ one daily bar.** This is the same convention the realism score
already relies on (engine log-returns are compared against daily-close stylized
facts); a horizon of ``h`` steps therefore reads as an ``h``-day-ahead view. It is
a modeling convention, not a fact — revisit if the engine ever moves to intraday
steps.

The forecast is an *agreement fraction*, not an invented probability: ``p_up`` is
literally the share of the N seeded replications whose cumulative return over the
horizon cleared ``+threshold_pct``. ``confidence`` is the winning share with its
denominator (``n_replications``) carried alongside — never report one without the
other. Ties resolve to NEUTRAL: when the replications cannot agree, the honest
verdict is "no direction".
"""
from __future__ import annotations

from typing import Sequence

from pydantic import BaseModel

from ai.engine.parameters import STATE_ORDER, AgentState
from ai.engine.population_engine import EngineRunResult

_ACCUMULATING = STATE_ORDER.index(AgentState.ACCUMULATING)
_FOMO = STATE_ORDER.index(AgentState.FOMO_BUYING)
_EXITING = STATE_ORDER.index(AgentState.EXITING)
_PANIC = STATE_ORDER.index(AgentState.PANIC_SELLING)
_BUY_STATES = (_ACCUMULATING, _FOMO)
_SELL_STATES = (_EXITING, _PANIC)


class EngineForecast(BaseModel):
    """One horizon's replication-distribution verdict. JSON-safe python floats."""

    horizon_steps: int
    threshold_pct: float
    n_replications: int

    # Replication agreement — fractions of n_replications, sum to 1.0.
    p_up: float
    p_down: float
    p_neutral: float

    direction: str  # "UP" | "DOWN" | "NEUTRAL"
    confidence: float  # the winning fraction, denominator = n_replications

    mean_return_pct: float
    median_return_pct: float
    per_replication_return_pct: list[float]

    # Engine-native aggregates at/over the horizon (capital-weighted).
    buy_fraction: float
    sell_fraction: float
    hold_fraction: float
    dominant_state: str
    mean_excess_demand: float
    mean_herding_direction: float
    mean_herding_intensity: float


def _mean(values: Sequence[float]) -> float:
    return float(sum(values) / len(values))


def _median(values: Sequence[float]) -> float:
    ordered = sorted(values)
    n = len(ordered)
    mid = n // 2
    if n % 2 == 1:
        return float(ordered[mid])
    return float((ordered[mid - 1] + ordered[mid]) / 2.0)


def derive_forecast(
    results: Sequence[EngineRunResult],
    *,
    horizon_steps: int,
    threshold_pct: float,
) -> EngineForecast:
    """Fold N replications into one horizon verdict. Raises on caller bugs.

    ``ValueError`` on empty results, a non-positive horizon, or a horizon longer
    than the shortest run — those are misuses, not data conditions.
    """
    if not results:
        raise ValueError("derive_forecast needs at least one engine run")
    if horizon_steps < 1:
        raise ValueError(f"horizon_steps must be >= 1, got {horizon_steps}")
    min_steps = min(r.steps for r in results)
    if horizon_steps > min_steps:
        raise ValueError(
            f"horizon_steps={horizon_steps} exceeds shortest run ({min_steps} steps)"
        )

    n = len(results)
    returns = [
        (r.prices[horizon_steps] / r.prices[0] - 1.0) * 100.0 for r in results
    ]

    ups = sum(1 for ret in returns if ret > threshold_pct)
    downs = sum(1 for ret in returns if ret < -threshold_pct)
    neutrals = n - ups - downs
    p_up, p_down, p_neutral = ups / n, downs / n, neutrals / n

    if ups > downs and ups > neutrals:
        direction, confidence = "UP", p_up
    elif downs > ups and downs > neutrals:
        direction, confidence = "DOWN", p_down
    else:
        # Includes every tie: no agreement means no direction.
        direction, confidence = "NEUTRAL", p_neutral

    # Capital-weighted state mix at the horizon step, averaged over replications.
    end_fractions = [
        _mean([r.state_fractions[horizon_steps - 1][s] for r in results])
        for s in range(len(STATE_ORDER))
    ]
    buy_fraction = sum(end_fractions[s] for s in _BUY_STATES)
    sell_fraction = sum(end_fractions[s] for s in _SELL_STATES)
    hold_fraction = 1.0 - buy_fraction - sell_fraction
    dominant_state = STATE_ORDER[end_fractions.index(max(end_fractions))].value

    # Step-series aggregates over the horizon window, averaged over replications.
    demand = _mean(
        [_mean(r.excess_demand[:horizon_steps]) for r in results]
    )
    herd_dir = _mean(
        [_mean(r.herding_direction[:horizon_steps]) for r in results]
    )
    herd_int = _mean(
        [_mean(r.herding_intensity[:horizon_steps]) for r in results]
    )

    return EngineForecast(
        horizon_steps=horizon_steps,
        threshold_pct=float(threshold_pct),
        n_replications=n,
        p_up=p_up,
        p_down=p_down,
        p_neutral=p_neutral,
        direction=direction,
        confidence=confidence,
        mean_return_pct=_mean(returns),
        median_return_pct=_median(returns),
        per_replication_return_pct=[float(r) for r in returns],
        buy_fraction=float(buy_fraction),
        sell_fraction=float(sell_fraction),
        hold_fraction=float(hold_fraction),
        dominant_state=dominant_state,
        mean_excess_demand=demand,
        mean_herding_direction=herd_dir,
        mean_herding_intensity=herd_int,
    )
