from __future__ import annotations

from datetime import date

import pytest

from ai.agents.news_agent import NewsAgent
from ai.agents.price_agent import PriceAgent
from ai.agents.sentiment_agent import SentimentAgent
from utils.logger import get_logger


@pytest.mark.asyncio
async def test_agent_output_matches_real_datastore(
    real_price_agent: PriceAgent,
    real_llm_agents,
    real_store,
    integration_end_date: date,
):
    logger = get_logger("test.dump")
    news_agent: NewsAgent = real_llm_agents["news_agent"]
    sentiment_agent: SentimentAgent = real_llm_agents["sentiment_agent"]

    prices = await real_price_agent.fetch_and_process(
        days=1,
        symbol="BTCUSDT",
        end_date=integration_end_date,
    )
    news = await news_agent.fetch_news_range(
        end_date=integration_end_date,
        days=1,
        asset="BTC",
        symbol="BTCUSDT",
    )
    sentiments = await sentiment_agent.analyze_all(news, symbol="BTCUSDT")

    logger.info("agent_prices=%s", prices)
    logger.info("agent_news=%s", news)
    logger.info("agent_sentiments=%s", sentiments)

    db_prices = await real_store.fetch_prices("BTCUSDT", integration_end_date, integration_end_date)
    db_news = await real_store.fetch_news("BTCUSDT", integration_end_date, integration_end_date)
    db_sentiments = await real_store.fetch_sentiments(
        "BTCUSDT",
        integration_end_date,
        integration_end_date,
    )

    assert db_prices == prices
    assert db_news == news
    assert db_sentiments == sentiments
