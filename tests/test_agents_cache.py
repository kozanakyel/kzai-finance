from datetime import date, datetime

import pytest

from ai.agents.news_agent import NewsAgent
from ai.agents.price_agent import PriceAgent
from ai.agents.sentiment_agent import SentimentAgent


class FakeBinanceService:
    def __init__(self, klines):
        self.klines = klines
        self.calls = 0

    def get_historical_klines(self, symbol, interval, start_str, end_str=None):
        self.calls += 1
        return self.klines


class FakePerplexityService:
    def __init__(self):
        self.calls = 0

    async def create_chat_completion(
        self,
        system_prompt,
        user_prompt,
        model=None,
        max_tokens=4096,
        response_format=None,
        temperature=0.2,
    ):
        self.calls += 1
        return "Perplexity summary"


class FakeOpenAIService:
    def __init__(self):
        self.calls = 0

    async def create_chat_completion(
        self,
        system_prompt,
        user_prompt,
        model=None,
        max_tokens=8192,
        response_format=None,
        temperature=0.7,
    ) -> str:
        self.calls += 1
        return """{
            "politics_score": 0.1,
            "fed_score": -0.1,
            "trader_score": 0.2,
            "bitcoin_score": 0.3,
            "overall_score": 0.15,
            "explanation": "Test explanation"
        }"""


def _kline(ts: datetime, open_p: float, high: float, low: float, close: float, volume: float, buy: float):
    ms = int(ts.timestamp() * 1000)
    return [ms, str(open_p), str(high), str(low), str(close), str(volume), 0, 0, 0, str(buy), 0, 0]


@pytest.mark.asyncio
async def test_price_agent_uses_cache(in_memory_store):
    store = in_memory_store
    await store.initialize()

    end_date = date(2024, 1, 15)
    klines = [
        _kline(datetime(2024, 1, 14, 0, 0, 0), 100, 105, 95, 102, 1000, 600),
        _kline(datetime(2024, 1, 14, 1, 0, 0), 102, 110, 100, 108, 800, 500),
        _kline(datetime(2024, 1, 15, 0, 0, 0), 108, 112, 107, 110, 900, 550),
        _kline(datetime(2024, 1, 15, 1, 0, 0), 110, 115, 109, 114, 700, 400),
    ]
    fake_service = FakeBinanceService(klines)
    agent = PriceAgent(service=fake_service, store=store)

    result_first = await agent.fetch_and_process(days=2, symbol="BTCUSDT", end_date=end_date)
    assert len(result_first) == 2
    assert fake_service.calls == 1

    result_second = await agent.fetch_and_process(days=2, symbol="BTCUSDT", end_date=end_date)
    assert result_second == result_first
    assert fake_service.calls == 1


@pytest.mark.asyncio
async def test_news_and_sentiment_agents_use_cache(in_memory_store):
    store = in_memory_store
    await store.initialize()

    perplexity = FakePerplexityService()
    openai = FakeOpenAIService()

    news_agent = NewsAgent(perplexity_service=perplexity, store=store)
    sentiment_agent = SentimentAgent(service=openai, store=store)

    end_date = date(2024, 1, 15)
    news_first = await news_agent.fetch_news_range(
        end_date=end_date,
        days=1,
        asset="BTC",
        symbol="BTCUSDT",
    )
    sentiments_first = await sentiment_agent.analyze_all(news_first, symbol="BTCUSDT")

    assert len(news_first) == 1
    assert len(sentiments_first) == 1
    assert perplexity.calls == 1
    assert openai.calls == 1

    news_second = await news_agent.fetch_news_range(
        end_date=end_date,
        days=1,
        asset="BTC",
        symbol="BTCUSDT",
    )
    sentiments_second = await sentiment_agent.analyze_all(news_second, symbol="BTCUSDT")

    assert news_second == news_first
    assert sentiments_second == sentiments_first
    assert perplexity.calls == 1
    assert openai.calls == 1
