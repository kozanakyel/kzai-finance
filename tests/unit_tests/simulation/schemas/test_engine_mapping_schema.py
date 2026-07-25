"""EngineParameterSignals / MappedEngineParams contract tests (plan 007)."""
from __future__ import annotations

import pytest
from pydantic import ValidationError

from ai.engine.parameters import EngineParams
from ai.schemas.simulation.engine_mapping import (
    NEUTRAL_SIGNALS,
    EngineParameterSignals,
    MappedEngineParams,
)


def test_defaults_are_neutral():
    signals = EngineParameterSignals()
    assert signals.crowd_excitement == 0.0
    assert signals.directional_bias == 0.0
    assert signals.news_shock == 0.0
    assert signals.uncertainty == 0.0
    assert signals.rationale == ""
    assert signals == NEUTRAL_SIGNALS


@pytest.mark.parametrize(
    "field,value",
    [
        ("crowd_excitement", 1.5),
        ("crowd_excitement", -1.5),
        ("directional_bias", 2.0),
        ("news_shock", -0.1),   # unipolar: no negative shock
        ("news_shock", 1.1),
        ("uncertainty", -0.5),
        ("uncertainty", 1.5),
    ],
)
def test_out_of_range_signals_rejected(field, value):
    """Never silently clipped — rejection is the agent-fallback trigger."""
    with pytest.raises(ValidationError):
        EngineParameterSignals(**{field: value})


def test_signals_are_frozen():
    signals = EngineParameterSignals(crowd_excitement=0.5)
    with pytest.raises(ValidationError):
        signals.crowd_excitement = 0.9


def test_partial_payload_defaults_missing_fields_to_neutral():
    """A partial LLM reply degrades gracefully, field by field."""
    signals = EngineParameterSignals.model_validate({"news_shock": 0.7})
    assert signals.news_shock == 0.7
    assert signals.crowd_excitement == 0.0
    assert signals.uncertainty == 0.0


def test_extra_keys_are_ignored():
    signals = EngineParameterSignals.model_validate(
        {"crowd_excitement": 0.2, "confidence": 0.9, "price_target": 120000}
    )
    assert signals.crowd_excitement == 0.2


def test_mapped_engine_params_json_round_trip():
    """JSON-safe by construction — the plan 008 playground contract."""
    mapped = MappedEngineParams(
        params=EngineParams(),
        signals=EngineParameterSignals(directional_bias=-0.4, rationale="test"),
        fallback=True,
    )
    rebuilt = MappedEngineParams.model_validate_json(mapped.model_dump_json())
    assert rebuilt == mapped
    assert rebuilt.fallback is True
    assert rebuilt.signals.rationale == "test"
