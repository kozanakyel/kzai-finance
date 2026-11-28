"""Real-data integration tests for XAIService."""

from __future__ import annotations

import os

import pytest
import pytest_asyncio
from openai import (
    APIConnectionError,
    APIError,
    BadRequestError,
    NotFoundError,
    PermissionDeniedError,
)

from app.config.settings import settings
from app.infra.llm.enums import XAIModelEnums
from app.infra.llm.xai_service import XAIService


def _require_env(name: str, settings_value: str | None = None) -> str:
    value = os.getenv(name, "").strip()
    if not value and settings_value:
        value = settings_value.strip()
    if not value:
        pytest.skip(f"{name} is required for real-data API tests.")
    return value


async def _run_or_skip_model_access(coro):
    try:
        return await coro
    except APIConnectionError as exc:
        pytest.skip(f"xAI API is not reachable from this environment: {exc}")
    except (BadRequestError, NotFoundError, PermissionDeniedError) as exc:
        message = str(exc).lower()
        if "model" in message and ("not found" in message or "access" in message):
            pytest.skip(f"Model is not available for this API key: {exc}")
        raise


@pytest_asyncio.fixture
async def xai_service() -> XAIService:  # type: ignore
    _require_env("XAI_API_KEY", settings.xai_api_key)
    service = XAIService(default_model=XAIModelEnums.GROK_4_1_FAST_REASONING.value)
    try:
        yield service
    finally:
        await service.client.close()


@pytest.mark.asyncio
async def test_xai_service_config():
    service = XAIService(default_model=XAIModelEnums.GROK_4_20_REASONING.value)
    try:
        assert service.default_model == XAIModelEnums.GROK_4_20_REASONING.value
        assert str(service.client.base_url) == "https://api.x.ai/v1/"
        assert XAIModelEnums.GROK_4 == "grok-4"
        assert XAIModelEnums.GROK_4_1_FAST_REASONING == "grok-4-1-fast-reasoning"
    finally:
        await service.client.close()


@pytest.mark.asyncio
async def test_xai_create_chat_completion_real(xai_service: XAIService):
    result = await _run_or_skip_model_access(
        xai_service.create_chat_completion(
            system_prompt="You are a concise assistant.",
            user_prompt="Reply with exactly: READY",
            model=XAIModelEnums.GROK_4_1_FAST_NON_REASONING.value,
            max_tokens=64,
            temperature=0.1,
        )
    )

    assert isinstance(result, str)
    assert result.strip()
    usage = xai_service.get_last_usage()
    assert usage is not None
    assert isinstance(usage, dict)
    print(f"Response: {result}")
    print(f"Usage: {usage}")


@pytest.mark.asyncio
async def test_xai_stream_chat_completion_real(xai_service: XAIService):
    chunks: list[str] = []
    for attempt in range(2):
        chunks = []
        try:
            async for chunk in xai_service.stream_chat_completion(
                system_prompt="You are a concise assistant.",
                user_prompt="Write one short sentence about Bitcoin market structure.",
                model=XAIModelEnums.GROK_4_1_FAST_NON_REASONING.value,
                max_tokens=128,
                temperature=0.3,
            ):
                chunks.append(chunk)
            break
        except APIConnectionError as exc:
            pytest.skip(f"xAI API is not reachable from this environment: {exc}")
        except APIError:
            if attempt == 1:
                raise

    streamed_text = "".join(chunks).strip()
    assert streamed_text
    usage = xai_service.get_last_usage()
    assert usage is not None
    assert isinstance(usage, dict)
    print(f"Streamed Result: {streamed_text}")
    print(f"Usage: {usage}")


@pytest.mark.asyncio
async def test_xai_web_search_real(xai_service: XAIService):
    result = await _run_or_skip_model_access(
        xai_service.create_web_search_response(
            system_prompt="You are a factual assistant. Keep the answer short and cite sources.",
            user_prompt="What is one important global market news story from the last 24 hours?",
            model=XAIModelEnums.GROK_4_1_FAST_REASONING.value,
            max_output_tokens=1024,
            max_tool_calls=1,
        )
    )
    if not result.text.strip():
        result = await _run_or_skip_model_access(
            xai_service.create_web_search_response(
                system_prompt="You are a factual assistant. Keep the answer short and cite sources.",
                user_prompt="What is one important global market news story from the last 24 hours?",
                model=XAIModelEnums.GROK_4_1_FAST_REASONING.value,
                max_output_tokens=2048,
                max_tool_calls=1,
            )
        )

    assert result.text.strip()
    print(f"Result: {result}")


@pytest.mark.asyncio
async def test_xai_x_search_real(xai_service: XAIService):
    result = await _run_or_skip_model_access(
        xai_service.create_x_search_response(
            system_prompt="You are a concise assistant. Summarize the X result briefly.",
            user_prompt="Find last one day popular 10 X posts about Bitcoin and list for line by line for all contesnts of the posts.",
            model=XAIModelEnums.GROK_4_1_FAST_REASONING.value,
            max_output_tokens=1024,
            max_tool_calls=1,
        )
    )
    if not result.text.strip():
        result = await _run_or_skip_model_access(
            xai_service.create_x_search_response(
                system_prompt="You are a concise assistant. Summarize the X result briefly.",
                user_prompt="Find one recent X post about Bitcoin and summarize it in one sentence.",
                model=XAIModelEnums.GROK_4_1_FAST_REASONING.value,
                max_output_tokens=2048,
                max_tool_calls=1,
            )
        )

    assert result.text.strip()
    print(f"Result: {result}")
