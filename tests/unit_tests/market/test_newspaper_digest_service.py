"""Unit tests for NewspaperDigestService — mocked LLM."""
from __future__ import annotations

import json
from unittest.mock import AsyncMock, MagicMock

import pytest

from app.config.ai_settings import LLMModelServiceConfig
from app.infra.llm.interfaces import IChatCompletionModel
from app.market.newspaper.newspaper_digest import NEWSPAPER_THEMES, NewspaperDigest
from app.market.newspaper.newspaper_digest_service import NewspaperDigestService
from app.shared.errors import ExternalAPIError


def _config(raw_response: str | Exception) -> LLMModelServiceConfig:
    mock_service = MagicMock(spec=IChatCompletionModel)
    if isinstance(raw_response, Exception):
        mock_service.create_chat_completion = AsyncMock(side_effect=raw_response)
    else:
        mock_service.create_chat_completion = AsyncMock(return_value=raw_response)
    config = MagicMock(spec=LLMModelServiceConfig)
    config.service = mock_service
    config.system_prompt = "test"
    config.model = "gpt-5-mini"
    config.max_tokens = 10_000
    config.response_format = {"type": "json_object"}
    config.reasoning_effort = None
    return config


@pytest.mark.asyncio
async def test_valid_json_becomes_digest_with_nulls_preserved() -> None:
    payload = {t: f"{t} summary" for t in NEWSPAPER_THEMES}
    payload["geopolitical_global"] = None
    service = NewspaperDigestService(config=_config(json.dumps(payload, ensure_ascii=False)))
    digest = await service.execute('{"asset":"BTC","report_date":"2026-08-01","sources":[]}')
    assert isinstance(digest, NewspaperDigest)
    assert digest.social_pulse == "social_pulse summary"
    assert digest.geopolitical_global is None
    assert digest.filled_count() == 5


@pytest.mark.asyncio
async def test_llm_error_raises_external_api_error() -> None:
    service = NewspaperDigestService(config=_config(RuntimeError("boom")))
    with pytest.raises(ExternalAPIError):
        await service.execute("{}")


@pytest.mark.asyncio
async def test_malformed_json_raises_external_api_error() -> None:
    service = NewspaperDigestService(config=_config("not json at all"))
    with pytest.raises(ExternalAPIError):
        await service.execute("{}")
