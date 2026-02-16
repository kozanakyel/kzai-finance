from __future__ import annotations

from datetime import date, timedelta

import pytest

from ai.agents.news_agent import NewsAgent
from ai.agents.price_agent import PriceAgent
from ai.agents.sentiment_agent import SentimentAgent
from core.domain.entities import DailySentiment, NewsItem


@pytest.mark.asyncio
async def test_price_agent_reuses_persisted_real_data(
    real_price_agent: PriceAgent,
    real_store,
    integration_end_date: date,
):
    result_first = await real_price_agent.fetch_and_process(
        days=2,
        symbol="BTCUSDT",
        end_date=integration_end_date,
    )
    result_second = await real_price_agent.fetch_and_process(
        days=2,
        symbol="BTCUSDT",
        end_date=integration_end_date,
    )

    assert result_first
    assert result_second == result_first
    persisted = await real_store.fetch_prices(
        "BTCUSDT",
        integration_end_date - timedelta(days=1),
        integration_end_date,
    )
    assert persisted == result_first


@pytest.mark.asyncio
async def test_news_and_sentiment_agents_reuse_persisted_real_data(
    real_llm_agents,
    real_store,
    integration_end_date: date,
):
    news_agent: NewsAgent = real_llm_agents["news_agent"]
    sentiment_agent: SentimentAgent = real_llm_agents["sentiment_agent"]

    news_first = await news_agent.fetch_news_range(
        end_date=integration_end_date,
        days=1,
        asset="BTC",
        symbol="BTCUSDT",
    )
    sentiments_first = await sentiment_agent.analyze_all(news_first, symbol="BTCUSDT")

    news_second = await news_agent.fetch_news_range(
        end_date=integration_end_date,
        days=1,
        asset="BTC",
        symbol="BTCUSDT",
    )
    sentiments_second = await sentiment_agent.analyze_all(news_second, symbol="BTCUSDT")

    assert news_first
    assert sentiments_first
    assert news_second == news_first
    assert sentiments_second == sentiments_first
    assert all(isinstance(item, NewsItem) for item in news_second)
    assert all(isinstance(item, DailySentiment) for item in sentiments_second)

    persisted_news = await real_store.fetch_news(
        "BTCUSDT",
        integration_end_date,
        integration_end_date,
    )
    persisted_sentiments = await real_store.fetch_sentiments(
        "BTCUSDT",
        integration_end_date,
        integration_end_date,
    )
    assert persisted_news == news_first
    assert persisted_sentiments == sentiments_first
