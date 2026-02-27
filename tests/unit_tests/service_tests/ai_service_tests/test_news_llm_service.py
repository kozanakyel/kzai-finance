"""Real integration test for NewsLLMService (Perplexity API)."""
import os
from datetime import date

import pytest

from core.config.settings import settings


def _require_perplexity():
    if not (os.getenv("PERPLEXITY_API_KEY", "").strip() or settings.perplexity_api_key.strip()):
        pytest.skip("PERPLEXITY_API_KEY required for real NewsLLMService test.")


@pytest.mark.asyncio
async def test_news_llm_service_returns_string():
    _require_perplexity()
    from ai.services.crypto.news_llm_service import NewsLLMService
    svc = NewsLLMService()
    result = await svc.fetch_for_date(date(2025, 1, 15), asset="BTC")
    assert isinstance(result, str)
    assert len(result) > 50


@pytest.mark.asyncio
async def test_news_llm_service_uses_prompt_constants():
    """Service system prompt must come from ai/prompts (not hardcoded)."""
    from ai.config.ai_settings import AI_SETTINGS
    from ai.prompts.crypto.news_prompt import NEWS_SYSTEM_PROMPT
    assert AI_SETTINGS.NEWS_SERVICE_CONFIG.system_prompt == NEWS_SYSTEM_PROMPT
