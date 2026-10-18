"""Real integration test for SentimentLLMService (OpenAI API)."""

import json
import os

import pytest
import pytest_asyncio

from ai.config.ai_settings import AI_SETTINGS, LLMModelServiceConfig
from ai.services.crypto.sentiment_llm_service import SentimentLLMService
from core.config.settings import settings
from infra.llm.openai_service import OpenAIService


def _require_openai():
    if not (os.getenv("OPENAI_API_KEY", "").strip() or settings.openai_api_key.strip()):
        pytest.skip("OPENAI_API_KEY required for real SentimentLLMService test.")


@pytest_asyncio.fixture
async def live_sentiment_llm_service():
    _require_openai()
    openai_service = OpenAIService()
    cfg = AI_SETTINGS.SENTIMENT_SERVICE_CONFIG
    service = SentimentLLMService(
        config=LLMModelServiceConfig(
            service=openai_service,
            system_prompt=cfg.system_prompt,
            model=cfg.model,
            max_tokens=cfg.max_tokens,
            response_format=cfg.response_format,
        )
    )
    try:
        yield service
    finally:
        await openai_service.client.close()


@pytest.mark.asyncio
async def test_sentiment_llm_service_returns_sentiment_response(
    live_sentiment_llm_service: SentimentLLMService,
):
    from ai.schemas.crypto.sentiment_response import SentimentResponse
    from pydantic import BaseModel

    svc = live_sentiment_llm_service
    news_text = (
        "Bitcoin surged 5% after the Federal Reserve signaled a pause in rate hikes. "
        "Institutional investors increased BTC positions. Macro sentiment is positive."
    )
    prompt = json.dumps({"asset": "BTC", "symbol": "BTCUSDT", "news_text": news_text}, ensure_ascii=False)
    result = await svc.execute(prompt=prompt)
    assert isinstance(result, SentimentResponse)
    assert isinstance(result, BaseModel)
    assert -1.0 <= result.overall_score <= 1.0
    assert -1.0 <= result.bitcoin_score <= 1.0


@pytest.mark.asyncio
async def test_sentiment_llm_service_uses_prompt_constants():
    from ai.config.ai_settings import AI_SETTINGS
    from ai.prompts.crypto.newspaper_sentiment_prompt import NEWSPAPER_SENTIMENT_SYSTEM_PROMPT

    assert AI_SETTINGS.SENTIMENT_SERVICE_CONFIG.system_prompt == NEWSPAPER_SENTIMENT_SYSTEM_PROMPT
