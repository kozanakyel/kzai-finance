"""Real-data integration tests for GroqService.

All tests make live API calls to Groq. Tests are skipped gracefully if
GROQ_API_KEY is not set in the environment or .env file.
Run with: pytest tests/unit_tests/service_tests/ai_service_tests/test_groq_service_real.py -s -v
"""
from __future__ import annotations

import os

import pytest
import pytest_asyncio

from core.config.settings import settings
from core.llm.enums import GroqModelEnums
from infra.llm.groq_service import GroqService


def _require_env(name: str, settings_value: str | None = None) -> str:
    value = os.getenv(name, "").strip()
    if not value and settings_value:
        value = settings_value.strip()
    if not value:
        pytest.skip(f"{name} is required for real-data API tests.")
    return value


def _safe(text: str, n: int = 300) -> str:
    """Truncate and strip non-ASCII for Windows cp1252 terminal."""
    if len(text) > n:
        text = text[:n] + "..."
    return text.encode("ascii", errors="replace").decode("ascii")


@pytest_asyncio.fixture
async def groq_service() -> GroqService:  # type: ignore
    _require_env("GROQ_API_KEY", settings.groq_api_key)
    service = GroqService(default_model=GroqModelEnums.LLAMA_3_3_70B)
    try:
        yield service
    finally:
        await service.client.close()


def test_groq_service_config():
    """Verify settings fields and enum values are present — no network call."""
    _require_env("GROQ_API_KEY", settings.groq_api_key)
    assert settings.groq_api_key, "groq_api_key must be non-empty"
    assert settings.groq_model, "groq_model must have a default"
    assert GroqModelEnums.LLAMA_3_3_70B == "llama-3.3-70b-versatile"
    assert GroqModelEnums.LLAMA_3_1_8B == "llama-3.1-8b-instant"
    print(f"\ngroq_model default: {settings.groq_model}")
    print(f"LLAMA_3_3_70B: {GroqModelEnums.LLAMA_3_3_70B}")


@pytest.mark.asyncio
async def test_groq_create_chat_completion_real(groq_service: GroqService):
    """Basic chat completion returns a non-empty response with usage tracking."""
    result = await groq_service.create_chat_completion(
        system_prompt="You are a concise assistant.",
        user_prompt="Reply with exactly: READY",
        max_tokens=64,
        temperature=0.1,
    )

    assert isinstance(result, str)
    assert result.strip()

    usage = groq_service.get_last_usage()
    assert usage is not None
    assert isinstance(usage, dict)

    print(f"\nResponse: {_safe(result)}")
    print(f"Usage: {usage}")


@pytest.mark.asyncio
async def test_groq_stream_chat_completion_real(groq_service: GroqService):
    """Streaming returns chunks that join into a non-empty response."""
    chunks: list[str] = []
    async for chunk in groq_service.stream_chat_completion(
        system_prompt="You are a concise assistant.",
        user_prompt="Write one short sentence about fast inference.",
        max_tokens=128,
        temperature=0.5,
    ):
        chunks.append(chunk)

    assert chunks, "Expected at least one streamed chunk"
    streamed_text = "".join(chunks).strip()
    assert streamed_text

    print(f"\nChunks received: {len(chunks)}")
    print(f"Streamed text: {_safe(streamed_text)}")


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "model_name",
    [
        GroqModelEnums.LLAMA_3_1_8B.value,
        GroqModelEnums.LLAMA_3_3_70B.value,
    ],
)
async def test_groq_multiple_models_real(groq_service: GroqService, model_name: str):
    """Each production model returns a valid non-empty response."""
    result = await groq_service.create_chat_completion(
        system_prompt="You are a concise assistant.",
        user_prompt="Name one benefit of fast language model inference.",
        model=model_name,
        max_tokens=128,
        temperature=0.5,
    )

    assert isinstance(result, str)
    assert result.strip()

    print(f"\nModel: {model_name}")
    print(f"Response: {_safe(result)}")
    print(f"Usage: {groq_service.get_last_usage()}")
