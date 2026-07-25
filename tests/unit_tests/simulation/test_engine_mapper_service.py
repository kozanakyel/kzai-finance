"""EngineParameterMapperService — mocked LLM, zero network (plan 007)."""
from __future__ import annotations

import json
from unittest.mock import AsyncMock, MagicMock

import pytest

from ai.config.ai_settings import LLMModelServiceConfig
from ai.services.simulation.engine_mapper_service import EngineParameterMapperService
from core.exceptions.errors import ExternalAPIError
from core.llm import IChatCompletionModel


def _make_config(raw_response: str) -> LLMModelServiceConfig:
    mock_service = MagicMock(spec=IChatCompletionModel)
    mock_service.create_chat_completion = AsyncMock(return_value=raw_response)
    config = MagicMock(spec=LLMModelServiceConfig)
    config.service = mock_service
    config.system_prompt = "test"
    config.model = "gpt-5-mini"
    config.max_tokens = 10_000
    config.response_format = {"type": "json_object"}
    return config


async def test_parses_full_signal_payload() -> None:
    payload = {
        "crowd_excitement": 0.6,
        "directional_bias": -0.2,
        "news_shock": 0.8,
        "uncertainty": 0.3,
        "rationale": "ETF headline day with mixed momentum.",
    }
    service = EngineParameterMapperService(
        _make_config(json.dumps(payload, ensure_ascii=False))
    )
    signals = await service.execute("prompt")
    assert signals.crowd_excitement == 0.6
    assert signals.directional_bias == -0.2
    assert signals.news_shock == 0.8
    assert signals.uncertainty == 0.3
    assert "ETF" in signals.rationale


async def test_partial_payload_degrades_to_neutral_fields() -> None:
    service = EngineParameterMapperService(_make_config('{"news_shock": 0.5}'))
    signals = await service.execute("prompt")
    assert signals.news_shock == 0.5
    assert signals.crowd_excitement == 0.0
    assert signals.rationale == ""


async def test_out_of_range_signal_raises_external_api_error() -> None:
    """Rejected, never clipped — the agent's fallback trigger."""
    service = EngineParameterMapperService(
        _make_config('{"crowd_excitement": 3.0}')
    )
    with pytest.raises(ExternalAPIError):
        await service.execute("prompt")


async def test_invalid_json_raises_external_api_error() -> None:
    service = EngineParameterMapperService(_make_config("not json at all"))
    with pytest.raises(ExternalAPIError):
        await service.execute("prompt")


async def test_llm_exception_wrapped_as_external_api_error() -> None:
    config = _make_config("{}")
    config.service.create_chat_completion = AsyncMock(
        side_effect=RuntimeError("API down")
    )
    service = EngineParameterMapperService(config)
    with pytest.raises(ExternalAPIError):
        await service.execute("prompt")
