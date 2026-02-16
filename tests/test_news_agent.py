from __future__ import annotations

from datetime import date, timedelta

import pytest

from ai.agents.news_agent import NewsAgent
from core.domain.entities import NewsItem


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
