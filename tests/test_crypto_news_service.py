from datetime import date

from services.crypto_news_service import CryptoNewsService


class FakeResponse:
    def __init__(self, payload):
        self.payload = payload

    def raise_for_status(self):
        return None

    def json(self):
        return self.payload


class FakeSession:
    def __init__(self, payload):
        self.payload = payload
        self.calls = []

    def get(self, url, params=None, timeout=30):
        self.calls.append({"url": url, "params": params, "timeout": timeout})
        return FakeResponse(self.payload)


def test_fetch_daily_news_filters_by_date():
    payload = {
        "articles": [
            {
                "title": "BTC surges",
                "url": "https://example.com/btc",
                "source": "Example",
                "published_at": "2024-01-15T12:00:00Z",
                "summary": "BTC rally continues.",
            },
            {
                "title": "ETH upgrade",
                "url": "https://example.com/eth",
                "source": "Example",
                "published_at": "2024-01-14T12:00:00Z",
                "summary": "ETH news.",
            },
        ]
    }
    session = FakeSession(payload)
    service = CryptoNewsService(base_url="https://cryptocurrency.cv", session=session)

    articles = service.fetch_daily_news(date(2024, 1, 15), ticker="BTC")

    assert len(articles) == 1
    assert articles[0].title == "BTC surges"
    assert articles[0].published_at == date(2024, 1, 15)
