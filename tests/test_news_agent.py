from datetime import date
import re

import pytest

from ai.agents.news_agent import NewsAgent
from core.domain.entities import NewsItem


class FakePerplexityService:
    def __init__(self):
        self.calls = []

    async def create_chat_completion(
        self,
        system_prompt,
        user_prompt,
        model=None,
        max_tokens=4096,
        response_format=None,
        temperature=0.2,
    ):
        prompt = user_prompt
        date_match = re.search(r"Date:\s*(\d{4}-\d{2}-\d{2})", prompt)
        asset_match = re.search(r"Asset:\s*([A-Z0-9]+)", prompt)
        payload = {
            "date": date_match.group(1) if date_match else "unknown",
            "asset": asset_match.group(1) if asset_match else "unknown",
        }
        self.calls.append(payload)
        return f"Perplexity summary for {payload['asset']} on {payload['date']}"


@pytest.mark.asyncio
async def test_news_agent_uses_cache(in_memory_store):
    store = in_memory_store
    await store.initialize()

    fake_service = FakePerplexityService()
    agent = NewsAgent(perplexity_service=fake_service, store=store)

    end_date = date(2024, 1, 15)
    result_first = await agent.fetch_news_range(
        end_date=end_date,
        days=2,
        asset="BTC",
        symbol="BTCUSDT",
    )

    assert len(result_first) == 2
    assert len(fake_service.calls) == 2

    result_second = await agent.fetch_news_range(
        end_date=end_date,
        days=2,
        asset="BTC",
        symbol="BTCUSDT",
    )

    assert result_second == result_first
    assert all(isinstance(item, NewsItem) for item in result_second)
    assert len(fake_service.calls) == 2

