"""Real integration test for SentimentLLMService (the configured provider, Claude since 2026-10-18)."""

import json

import pytest
import pytest_asyncio

from app.config.settings import settings
from app.market.sentiment.sentiment_llm_service import SentimentLLMService


def _require_anthropic():
    if not settings.anthropic_api_key.strip():
        pytest.skip("ANTHROPIC_API_KEY (or KZAI_ANTHROPIC_API_KEY) required for real SentimentLLMService test.")


@pytest_asyncio.fixture
async def live_sentiment_llm_service():
    """The configured service and model (Claude since 2026-10-18), not a hand-built one."""
    _require_anthropic()
    service = SentimentLLMService()
    try:
        yield service
    finally:
        await service.config.service.client.close()


@pytest.mark.cost  # a real model call: never in a bare `pytest`
@pytest.mark.asyncio
async def test_sentiment_llm_service_returns_sentiment_response(
    live_sentiment_llm_service: SentimentLLMService,
):
    from pydantic import BaseModel

    from app.market.sentiment.sentiment_response import SentimentResponse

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
    from app.config.ai_settings import AI_SETTINGS
    from app.market.sentiment.newspaper_sentiment_prompt import (
        NEWSPAPER_SENTIMENT_SYSTEM_PROMPT,
    )

    assert AI_SETTINGS.SENTIMENT_SERVICE_CONFIG.system_prompt == NEWSPAPER_SENTIMENT_SYSTEM_PROMPT
