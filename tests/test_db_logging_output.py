from datetime import date, datetime

import pytest

from agents.news_agent import NewsAgent
from agents.price_agent import PriceAgent
from agents.sentiment_agent import SentimentAgent
from storage.store import DataStore
from utils.logger import get_logger


class FakeBinanceService:
    def __init__(self, klines):
        self.klines = klines

    def get_historical_klines(self, symbol, interval, start_str, end_str=None):
        return self.klines


class FakePerplexityService:
    def chat(self, messages, model=None):
        return "Perplexity summary"


class FakeOpenAIService:
    def chat(self, messages, response_format=None, temperature=0.7) -> str:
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
async def test_db_logging_and_dump(tmp_path):
    logger = get_logger("test.dump")
    db_path = tmp_path / "dump.db"
    store = DataStore(db_path=str(db_path))
    await store.initialize()

    klines = [
        _kline(datetime(2024, 1, 15, 0, 0, 0), 100, 105, 95, 102, 1000, 600),
        _kline(datetime(2024, 1, 15, 1, 0, 0), 102, 110, 100, 108, 800, 500),
    ]
    price_agent = PriceAgent(service=FakeBinanceService(klines), store=store)
    news_agent = NewsAgent(perplexity_service=FakePerplexityService(), store=store)
    sentiment_agent = SentimentAgent(service=FakeOpenAIService(), store=store)

    end_date = date(2024, 1, 15)
    prices = await price_agent.fetch_and_process(days=1, symbol="BTCUSDT", end_date=end_date)
    news = await news_agent.fetch_news_range(end_date=end_date, days=1, asset="BTC", symbol="BTCUSDT")
    sentiments = await sentiment_agent.analyze_all(news, symbol="BTCUSDT")

    logger.info("agent_prices=%s", prices)
    logger.info("agent_news=%s", news)
    logger.info("agent_sentiments=%s", sentiments)

    db_prices = await store.fetch_prices("BTCUSDT", end_date, end_date)
    db_news = await store.fetch_news("BTCUSDT", end_date, end_date)
    db_sentiments = await store.fetch_sentiments("BTCUSDT", end_date, end_date)

    logger.info("db_prices=%s", db_prices)
    logger.info("db_news=%s", db_news)
    logger.info("db_sentiments=%s", db_sentiments)

    assert db_prices == prices
    assert db_news == news
    assert db_sentiments == sentiments
