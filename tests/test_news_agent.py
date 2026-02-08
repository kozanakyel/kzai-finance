from datetime import date

from agents.news_agent import NewsAgent


class FakePerplexityService:
    def __init__(self):
        self.calls = []

    def fetch_daily_news(self, date, asset="BTC", context=None):
        self.calls.append({"date": date, "asset": asset, "context": context})
        return f"Perplexity summary for {asset} on {date}"


def test_news_agent_uses_perplexity_only():
    fake_service = FakePerplexityService()
    agent = NewsAgent(perplexity_service=fake_service)

    result = agent.fetch_news_range(end_date=date(2024, 1, 15), days=1, asset="BTC")

    assert len(result) == 1
    assert result[0]["content"] == "Perplexity summary for BTC on 2024-01-15"
    assert fake_service.calls == [{"date": "2024-01-15", "asset": "BTC", "context": None}]
