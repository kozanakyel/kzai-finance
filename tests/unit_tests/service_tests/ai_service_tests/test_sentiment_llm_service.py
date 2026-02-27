"""Real integration test for SentimentLLMService (OpenAI API)."""
import os

import pytest

from core.config.settings import settings


def _require_openai():
    if not (os.getenv("OPENAI_API_KEY", "").strip() or settings.openai_api_key.strip()):
        pytest.skip("OPENAI_API_KEY required for real SentimentLLMService test.")


@pytest.mark.asyncio
async def test_sentiment_llm_service_returns_sentiment_response():
    _require_openai()
    from ai.schemas.crypto.sentiment_response import SentimentResponse
    from ai.services.crypto.sentiment_llm_service import SentimentLLMService
    from pydantic import BaseModel

    svc = SentimentLLMService()
    news_text = (
        "Bitcoin surged 5% after the Federal Reserve signaled a pause in rate hikes. "
        "Institutional investors increased BTC positions. Macro sentiment is positive."
    )
    result = await svc.analyze(news_text)
    assert isinstance(result, SentimentResponse)
    assert isinstance(result, BaseModel)
    assert -1.0 <= result.overall_score <= 1.0
    assert -1.0 <= result.bitcoin_score <= 1.0


@pytest.mark.asyncio
async def test_sentiment_llm_service_uses_prompt_constants():
    from ai.config.ai_settings import AI_SETTINGS
    from ai.prompts.crypto.sentiment_prompt import SENTIMENT_SYSTEM_PROMPT
    assert AI_SETTINGS.SENTIMENT_SERVICE_CONFIG.system_prompt == SENTIMENT_SYSTEM_PROMPT
