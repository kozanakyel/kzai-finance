"""Real integration test for NewsLLMService (Perplexity API)."""

import json
import os
from datetime import date

import pytest
import pytest_asyncio

from ai.config.ai_settings import AI_SETTINGS, LLMModelServiceConfig
from ai.services.crypto.news_llm_service import NewsLLMService
from core.config.settings import settings
from infra.llm.perplexity_service import PerplexityService


def _require_perplexity():
    if not (
        os.getenv("PERPLEXITY_API_KEY", "").strip()
        or settings.perplexity_api_key.strip()
    ):
        pytest.skip("PERPLEXITY_API_KEY required for real NewsLLMService test.")


@pytest_asyncio.fixture
async def live_news_llm_service():
    _require_perplexity()
    perplexity = PerplexityService()
    cfg = AI_SETTINGS.NEWS_SERVICE_CONFIG
    service = NewsLLMService(
        config=LLMModelServiceConfig(
            service=perplexity,
            system_prompt=cfg.system_prompt,
            model=cfg.model,
            max_tokens=cfg.max_tokens,
            response_format=cfg.response_format,
        )
    )
    try:
        yield service
    finally:
        await perplexity.client.close()


@pytest.mark.asyncio
async def test_news_llm_service_returns_string(live_news_llm_service: NewsLLMService):
    svc = live_news_llm_service
    prompt = json.dumps(
        {"target_date": "2025-01-15", "asset": "BTC"}, ensure_ascii=False
    )
    result = await svc.execute(prompt=prompt)
    assert isinstance(result, str)
    assert len(result) > 50


@pytest.mark.asyncio
async def test_news_llm_service_uses_prompt_constants():
    """Service system prompt must come from ai/prompts (not hardcoded)."""
    from ai.config.ai_settings import AI_SETTINGS
    from ai.prompts.crypto.news_prompt import NEWS_SYSTEM_PROMPT

    assert AI_SETTINGS.NEWS_SERVICE_CONFIG.system_prompt == NEWS_SYSTEM_PROMPT
