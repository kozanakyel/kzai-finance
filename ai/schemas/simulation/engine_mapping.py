"""Typed output of the daily LLM engine-parameter mapper (plan 007).

The LLM never emits raw genes: it emits :class:`EngineParameterSignals` — four
bounded, interpretable readings of today's context — and the deterministic
``ai/engine/parameter_mapping.signals_to_params()`` turns them into a clipped
tilt on the tuned default θ. All-neutral signals map to *exactly*
``EngineParams()`` (identity), so a failed or garbled LLM call degrades to the
plan 006 realism-verified baseline, never to something new.
"""
from __future__ import annotations

from pydantic import BaseModel, Field

from ai.engine.parameters import EngineParams


class EngineParameterSignals(BaseModel):
    """The four bounded signals a news/sentiment read can actually justify.

    Frozen: signals are a point-in-time reading, never mutated downstream.
    Missing fields default to neutral, so a partial LLM reply degrades
    gracefully; out-of-range values are rejected (→ agent fallback), not
    silently clipped.
    """

    crowd_excitement: float = Field(
        default=0.0, ge=-1.0, le=1.0,
        description="fear (-1) .. euphoria (+1); moves imitation/herding",
    )
    directional_bias: float = Field(
        default=0.0, ge=-1.0, le=1.0,
        description="bearish (-1) .. bullish (+1); tilts entry/exit flows",
    )
    news_shock: float = Field(
        default=0.0, ge=0.0, le=1.0,
        description="calm (0) .. major-event day (1); raises noise + activity",
    )
    uncertainty: float = Field(
        default=0.0, ge=0.0, le=1.0,
        description="consensus (0) .. disagreement (1); disperses conviction",
    )
    rationale: str = ""  # surfaced in the app / CLI, never parsed

    model_config = {"frozen": True}


NEUTRAL_SIGNALS = EngineParameterSignals()


class MappedEngineParams(BaseModel):
    """The mapper's full answer: the θ to run plus how it was obtained.

    JSON-safe by construction (floats, strings, bools only) so plan 008 can
    render it with zero plumbing. ``fallback=True`` means the LLM call failed
    and ``params`` is exactly the tuned default θ.
    """

    params: EngineParams
    signals: EngineParameterSignals
    fallback: bool = False
