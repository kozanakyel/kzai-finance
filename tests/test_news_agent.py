from datetime import date

from agents.news_agent import NewsAgent
from services.crypto_news_service import CryptoNewsArticle


class FakeNewsService:
    def fetch_daily_news(self, target_date, ticker=None, limit=None):
        return [
            CryptoNewsArticle(
                title="BTC headlines",
                url="https://example.com",
                source="Example",
                published_at=target_date,
                summary="Sample summary",
            )
        ]


class FakePerplexityService:
    def fetch_daily_news(self, date, asset="BTC", context=None):
        return f"Perplexity summary for {asset} on {date}"


def test_news_agent_combines_sources():
    agent = NewsAgent(
        news_service=FakeNewsService(),
        perplexity_service=FakePerplexityService(),
    )

    result = agent.fetch_news_range(end_date=date(2024, 1, 15), days=1, asset="BTC")

    assert len(result) == 1
    assert "Perplexity summary" in result[0]["content"]
    assert "Daily Headlines" in result[0]["content"]
