"""Deterministic signals → θ tilt (plan 007 §2). Pure python, zero LLM.

This is the only bridge between the daily LLM read and the numeric engine:
:func:`signals_to_params` applies bounded, interpretable adjustments to a base
θ (the plan 006 realism-tuned defaults unless told otherwise) and clips every
result to the gene bounds — the same constants ``GENE_SPECS`` is built from,
so there is no second source of truth.

Three properties, all pinned by ``tests/unit_tests/engine/test_parameter_mapping.py``:

1. **Identity at neutral** — all-zero signals return the base θ unchanged.
2. **Bounded by construction** — extreme signals can never leave gene bounds.
3. **Shares and memory windows are untouchable** — no code path writes them;
   a news day changes crowd behavior, not who the crowd is.

The tilt factors below are a first guess, like the original hand-set θ was.
They live here, in one place, so plan 008's playground makes their effect
visible and cheap to revise.
"""
from __future__ import annotations

from ai.engine.parameters import (
    ACTIVE_FRACTION_BOUNDS,
    EPS_BOUNDS,
    HERDING_THRESHOLD_BOUNDS,
    IMITATION_STRENGTH_BOUNDS,
    NOISE_SIGMA_BOUNDS,
    PARETO_ALPHA_BOUNDS,
    TREND_BETA_BOUNDS,
    EngineParams,
)
from ai.schemas.simulation.engine_mapping import EngineParameterSignals

# ── Tilt factors (plan 007 §2) ───────────────────────────────────────────────

EXCITEMENT_IMITATION_FACTOR = 0.3   # euphoria strengthens the imitation channel
EXCITEMENT_THRESHOLD_FACTOR = 0.3   # ... and lowers the herding trigger
BIAS_EPS_OFFSET = 0.2               # bullish read opens entry flow, closes exit flow
SHOCK_NOISE_FACTOR = 1.0            # event days are noisier
SHOCK_ACTIVITY_FACTOR = 0.5         # ... and busier
UNCERTAINTY_PARETO_FACTOR = 0.2     # dispersed conviction thins whale dominance
UNCERTAINTY_TREND_FACTOR = 0.3      # ... and weakens trend-following


def _clip(value: float, bounds: tuple[float, float]) -> float:
    low, high = bounds
    return min(max(value, low), high)


def signals_to_params(
    signals: EngineParameterSignals,
    base: EngineParams | None = None,
) -> EngineParams:
    """Tilt ``base`` (default: the tuned θ) by today's signals, clipped to bounds."""
    base = base if base is not None else EngineParams()
    excitement = signals.crowd_excitement
    bias = signals.directional_bias
    shock = signals.news_shock
    uncertainty = signals.uncertainty

    updates = {
        "imitation_strength": _clip(
            base.imitation_strength * (1.0 + EXCITEMENT_IMITATION_FACTOR * excitement),
            IMITATION_STRENGTH_BOUNDS,
        ),
        "herding_threshold": _clip(
            base.herding_threshold / (1.0 + EXCITEMENT_THRESHOLD_FACTOR * excitement),
            HERDING_THRESHOLD_BOUNDS,
        ),
        "eps_entry": _clip(base.eps_entry + BIAS_EPS_OFFSET * bias, EPS_BOUNDS),
        "eps_exit": _clip(base.eps_exit - BIAS_EPS_OFFSET * bias, EPS_BOUNDS),
        "noise_sigma": _clip(
            base.noise_sigma * (1.0 + SHOCK_NOISE_FACTOR * shock), NOISE_SIGMA_BOUNDS
        ),
        "base_active_fraction": _clip(
            base.base_active_fraction * (1.0 + SHOCK_ACTIVITY_FACTOR * shock),
            ACTIVE_FRACTION_BOUNDS,
        ),
        "pareto_alpha": _clip(
            base.pareto_alpha * (1.0 + UNCERTAINTY_PARETO_FACTOR * uncertainty),
            PARETO_ALPHA_BOUNDS,
        ),
        "trend_beta": _clip(
            base.trend_beta * (1.0 - UNCERTAINTY_TREND_FACTOR * uncertainty),
            TREND_BETA_BOUNDS,
        ),
    }
    # Rebuild through the constructor so every validator runs — never
    # model_copy(update=...), which would skip them.
    return EngineParams(**{**base.model_dump(), **updates})
