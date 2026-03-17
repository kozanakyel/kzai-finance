from __future__ import annotations

import os
import uuid

import pytest
import pytest_asyncio
from openai import APIError, BadRequestError, NotFoundError, PermissionDeniedError

from core.config.settings import settings
from core.llm.enums import OpenAIModelEnums
from infra.llm.openai_service import OpenAIService
from infra.llm.openai_vector_store_service import OpenAIVectorStoreService
from infra.llm.perplexity_service import PerplexityService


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
    except (BadRequestError, NotFoundError, PermissionDeniedError) as exc:
        message = str(exc).lower()
        if "model" in message and ("not found" in message or "access" in message):
            pytest.skip(f"Model is not available for this API key: {exc}")
        raise


@pytest_asyncio.fixture
async def openai_service() -> OpenAIService: # type: ignore
    _require_env("OPENAI_API_KEY", settings.openai_api_key)
    service = OpenAIService(default_model=OpenAIModelEnums.GPT_5_MINI_ALIAS.value)
    try:
        yield service
    finally:
        await service.client.close()


@pytest_asyncio.fixture
async def perplexity_service() -> PerplexityService: # type: ignore
    _require_env("PERPLEXITY_API_KEY", settings.perplexity_api_key)
    service = PerplexityService()
    try:
        yield service
    finally:
        await service.client.close()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "model_name",
    [
        OpenAIModelEnums.GPT_5_MINI_ALIAS.value,
        OpenAIModelEnums.GPT_5_NANO_ALIAS.value,
        OpenAIModelEnums.GPT_5_2.value,
    ],
)
async def test_openai_responses_api_real_models_and_usage(
    openai_service: OpenAIService,
    model_name: str,
):
    result = await _run_or_skip_model_access(
        openai_service.create_response(
            system_prompt="You are a concise assistant.",
            user_prompt="Reply with exactly: READY",
            model=model_name,
            max_output_tokens=64,
            reasoning_effort="low",
        )
    )

    assert isinstance(result.text, str)
    assert result.text.strip()
    assert result.usage is not None
    assert isinstance(openai_service.get_last_usage(), dict)
    print(f"Result: {result}")


@pytest.mark.asyncio
async def test_openai_web_search_tool_real(openai_service: OpenAIService):
    result = await _run_or_skip_model_access(
        openai_service.create_web_search_response(
            system_prompt="You are a factual assistant. Keep the answer short and include sources.",
            user_prompt="What is one positive global news story from today?",
            model=OpenAIModelEnums.GPT_5_MINI_ALIAS.value,
            max_output_tokens=1024,
            include_sources=True,
            reasoning_effort="low",
            max_tool_calls=1,
        )
    )
    if not result.text.strip():
        result = await _run_or_skip_model_access(
            openai_service.create_web_search_response(
                system_prompt="You are a factual assistant. Keep the answer short and include sources.",
                user_prompt="What is one positive global news story from today?",
                model=OpenAIModelEnums.GPT_5_MINI_ALIAS.value,
                max_output_tokens=2048,
                include_sources=True,
                reasoning_effort="low",
                max_tool_calls=1,
            )
        )

    assert result.text.strip()
    assert any(call.get("type") == "web_search_call" for call in result.tool_calls)
    assert result.citations or any("sources" in call for call in result.tool_calls)
    print(f"Result: {result}")


@pytest.mark.asyncio
async def test_openai_stream_response_real(openai_service: OpenAIService):
    chunks: list[str] = []
    for attempt in range(2):
        chunks = []
        try:
            async for chunk in openai_service.stream_response(
                system_prompt="You are a concise assistant.",
                user_prompt="Write one short sentence about BTC market structure.",
                model=OpenAIModelEnums.GPT_5_MINI_ALIAS.value,
                max_output_tokens=128,
                reasoning_effort="low",
            ):
                chunks.append(chunk)
            break
        except APIError:
            if attempt == 1:
                raise

    streamed_text = "".join(chunks).strip()
    assert streamed_text
    usage = openai_service.get_last_usage()
    assert usage is not None
    assert isinstance(usage, dict)
    print(f"Streamed Result: {streamed_text}")
    print(f"Usage: {usage}")


@pytest.mark.asyncio
async def test_openai_vector_store_and_file_search_real(
    openai_service: OpenAIService,
    tmp_path,
):
    vector_store_service = OpenAIVectorStoreService()
    unique_token = f"ORBITAL-ALPHA-{uuid.uuid4().hex[:8].upper()}"
    test_file = tmp_path / "openai_file_search_context.txt"
    test_file.write_text(
        (
            f"Integration token: {unique_token}\n"
            "This file is used to validate OpenAI Responses file_search + vector store flow."
        ),
        encoding="utf-8",
    )

    vector_store = await vector_store_service.create_vector_store(
        name=f"juve-test-vs-{uuid.uuid4().hex[:8]}",
        description="Real-data integration test for file_search",
        expires_days=1,
    )

    uploaded_file = None
    try:
        uploaded_file, _ = await vector_store_service.upload_and_attach_file(
            vector_store_id=vector_store.id,
            file_path=str(test_file),
        )
        await vector_store_service.wait_until_vector_store_file_ready(
            vector_store_id=vector_store.id,
            file_id=uploaded_file.id,
            timeout_seconds=300.0,
            poll_interval_seconds=2.0,
        )

        file_search_result = await _run_or_skip_model_access(
            openai_service.create_file_search_response(
                system_prompt="Answer only using file_search context.",
                user_prompt="What is the integration token? Return token only.",
                vector_store_ids=[vector_store.id],
                model=OpenAIModelEnums.GPT_5_MINI_ALIAS.value,
                max_output_tokens=256,
                reasoning_effort="low",
            )
        )
        if unique_token not in file_search_result.text:
            file_search_result = await _run_or_skip_model_access(
                openai_service.create_file_search_response(
                    system_prompt="Answer only using file_search context.",
                    user_prompt="Return the exact integration token from the document.",
                    vector_store_ids=[vector_store.id],
                    model=OpenAIModelEnums.GPT_5_MINI_ALIAS.value,
                    max_output_tokens=512,
                    reasoning_effort="low",
                )
            )
        assert unique_token in file_search_result.text

        vector_hits = await vector_store_service.search_vector_store(
            vector_store_id=vector_store.id,
            query="integration token",
            max_num_results=3,
            rewrite_query=True,
        )
        assert vector_hits
    finally:
        if uploaded_file is not None:
            try:
                await vector_store_service.delete_file(uploaded_file.id)
            except APIError:
                pass
        try:
            await vector_store_service.delete_vector_store(vector_store.id)
        except APIError:
            pass
        await vector_store_service.client.close()


@pytest.mark.asyncio
async def test_openai_file_search_error_real(openai_service: OpenAIService):
    with pytest.raises((BadRequestError, NotFoundError, APIError, PermissionDeniedError)):
        await openai_service.create_file_search_response(
            system_prompt="You are a test assistant.",
            user_prompt="Read the file and answer with one sentence.",
            vector_store_ids=["vs_invalid_for_real_test"],
            model=OpenAIModelEnums.GPT_5_MINI_ALIAS.value,
            max_output_tokens=64,
            reasoning_effort="low",
        )


@pytest.mark.asyncio
async def test_compare_openai_web_search_and_perplexity_real(
    openai_service: OpenAIService,
    perplexity_service: PerplexityService,
):
    prompt = "Provide one important crypto market headline from the last 24 hours and cite source."
    openai_result = await _run_or_skip_model_access(
        openai_service.create_web_search_response(
            system_prompt="You are a concise financial news assistant.",
            user_prompt=prompt,
            model=OpenAIModelEnums.GPT_5_MINI_ALIAS.value,
            max_output_tokens=1024,
            include_sources=True,
            reasoning_effort="low",
            max_tool_calls=1,
        )
    )
    if not openai_result.text.strip():
        openai_result = await _run_or_skip_model_access(
            openai_service.create_web_search_response(
                system_prompt="You are a concise financial news assistant.",
                user_prompt=prompt,
                model=OpenAIModelEnums.GPT_5_MINI_ALIAS.value,
                max_output_tokens=2048,
                include_sources=True,
                reasoning_effort="low",
                max_tool_calls=1,
            )
        )
    perplexity_result = await perplexity_service.create_chat_completion(
        system_prompt="You are a concise financial news assistant. Include source URL.",
        user_prompt=prompt,
        max_tokens=256,
        temperature=0.2,
    )

    assert openai_result.text.strip()
    assert perplexity_result.strip()
    
    print(f"OpenAI Result: {openai_result}")
    print(f"Perplexity Result: {perplexity_result}")
    # for perplexity results we have also need to go to urls including which have and urls classsified for but website and youtube urls 
    # we need url extractor agent from all news data api.
