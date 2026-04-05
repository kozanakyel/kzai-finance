from __future__ import annotations

import json
import logging
import os
from datetime import date, timedelta

import pytest

from ai.config.ai_settings import AI_SETTINGS, LLMModelServiceConfig
from ai.agents.news_agent import NewsAgent
from ai.services.crypto.news_llm_service import NewsLLMService
from core.domain.entities import NewsItem

logger = logging.getLogger(__name__)


def _require_perplexity():
    from core.config.settings import settings

    if not (
        os.getenv("PERPLEXITY_API_KEY", "").strip()
        or settings.perplexity_api_key.strip()
    ):
        pytest.skip("PERPLEXITY_API_KEY required for live NewsLLMService test.")


# ── Existing cache-round-trip test ───────────────────────────────────────────


@pytest.mark.asyncio
async def test_news_agent_fetches_and_reuses_real_data(
    real_llm_agents,
    real_store,
    integration_end_date: date,
):
    news_agent: NewsAgent = real_llm_agents["news_agent"]
    start_date = integration_end_date - timedelta(days=1)

    result_first = await news_agent.fetch_news_range(
        end_date=integration_end_date,
        days=2,
        asset="BTC",
        symbol="BTCUSDT",
    )
    result_second = await news_agent.fetch_news_range(
        end_date=integration_end_date,
        days=2,
        asset="BTC",
        symbol="BTCUSDT",
    )

    assert len(result_first) == 2
    assert result_second == result_first
    assert all(isinstance(item, NewsItem) for item in result_second)
    assert all(item.content.strip() for item in result_second)

    persisted = await real_store.fetch_news("BTCUSDT", start_date, integration_end_date)
    assert persisted == result_first


# ── NewsLLMService direct call — BTC (bypasses DB entirely) ──────────────────


@pytest.mark.asyncio
async def test_news_llm_service_direct_btc(real_llm_agents, integration_end_date: date):
    """Call NewsLLMService.execute directly and print the raw LLM output."""
    _require_perplexity()

    live_perplexity = real_llm_agents["perplexity_service"]
    cfg = AI_SETTINGS.NEWS_SERVICE_CONFIG
    svc = NewsLLMService(
        config=LLMModelServiceConfig(
            service=live_perplexity,
            system_prompt=cfg.system_prompt,
            model=cfg.model,
            max_tokens=cfg.max_tokens,
            response_format=cfg.response_format,
        )
    )
    target_date = integration_end_date - timedelta(days=1)

    prompt = json.dumps(
        {"target_date": target_date.isoformat(), "asset": "BTC"}, ensure_ascii=False
    )
    result = await svc.execute(prompt=prompt)

    assert isinstance(result, str)
    assert result.strip(), "Expected non-empty news summary from LLM"

    logger.info("--- NewsLLMService direct BTC result ---")
    logger.info("  date   : %s", target_date)
    logger.info("  chars  : %d", len(result))
    logger.info("  snippet: %s", result[:300].replace("\n", " "))
    print(f"\n[NewsLLMService BTC] date={target_date}  chars={len(result)}")
    print(f"  {result}")


# ── NewsLLMService direct call — ETH (different asset: see LLM coverage) ─────


@pytest.mark.asyncio
async def test_news_llm_service_direct_eth(real_llm_agents, integration_end_date: date):
    """Fetch ETH news directly from the LLM to see cross-asset coverage."""
    _require_perplexity()

    live_perplexity = real_llm_agents["perplexity_service"]
    cfg = AI_SETTINGS.NEWS_SERVICE_CONFIG
    svc = NewsLLMService(
        config=LLMModelServiceConfig(
            service=live_perplexity,
            system_prompt=cfg.system_prompt,
            model=cfg.model,
            max_tokens=cfg.max_tokens,
            response_format=cfg.response_format,
        )
    )
    target_date = integration_end_date - timedelta(days=1)

    prompt = json.dumps(
        {"target_date": target_date.isoformat(), "asset": "ETH"}, ensure_ascii=False
    )
    result = await svc.execute(prompt=prompt)

    assert isinstance(result, str)
    assert result.strip(), "Expected non-empty ETH news summary from LLM"

    logger.info("--- NewsLLMService direct ETH result ---")
    logger.info("  date   : %s", target_date)
    logger.info("  chars  : %d", len(result))
    logger.info("  snippet: %s", result[:300].replace("\n", " "))
    print(f"\n[NewsLLMService ETH] date={target_date}  chars={len(result)}")
    print(f"  {result[:400]}")


# ── NewsAgent._fetch_one — bypasses DB cache, forces a live LLM call ─────────


@pytest.mark.asyncio
async def test_news_agent_fetch_one_live_btc(
    real_llm_agents, integration_end_date: date
):
    """Call NewsAgent._fetch_one directly so we see the raw NewsItem from LLM
    (the cache layer inside fetch_news_range is completely skipped)."""
    news_agent: NewsAgent = real_llm_agents["news_agent"]
    target_date = integration_end_date - timedelta(days=2)

    item = await news_agent._fetch_one(target_date, "BTC")

    assert isinstance(item, NewsItem)
    assert item.date == target_date
    assert item.content.strip()

    logger.info("--- NewsAgent._fetch_one BTC ---")
    logger.info("  date    : %s", item.date)
    logger.info("  chars   : %d", len(item.content))
    logger.info("  snippet : %s", item.content[:300].replace("\n", " "))
    print(f"\n[NewsAgent._fetch_one BTC] date={item.date}  chars={len(item.content)}")
    print(f"  {item.content[:400]}")


@pytest.mark.asyncio
async def test_news_agent_fetch_one_live_eth(
    real_llm_agents, integration_end_date: date
):
    """Same as above but for ETH to compare asset-specific LLM outputs."""
    news_agent: NewsAgent = real_llm_agents["news_agent"]
    target_date = integration_end_date - timedelta(days=2)

    item = await news_agent._fetch_one(target_date, "ETH")

    assert isinstance(item, NewsItem)
    assert item.date == target_date
    assert item.content.strip()

    logger.info("--- NewsAgent._fetch_one ETH ---")
    logger.info("  date    : %s", item.date)
    logger.info("  chars   : %d", len(item.content))
    logger.info("  snippet : %s", item.content[:300].replace("\n", " "))
    print(f"\n[NewsAgent._fetch_one ETH] date={item.date}  chars={len(item.content)}")
    print(f"  {item.content[:400]}")
