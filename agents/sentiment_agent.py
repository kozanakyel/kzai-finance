"""
Sentiment Agent - Analyzes sentiment of news data using OpenAI.
"""
from services.openai_service import OpenAIService
from models.schemas import DailySentiment


class SentimentAgent:
    """Agent for analyzing sentiment of news data."""

    def __init__(self):
        self.service = OpenAIService()

    def analyze_all(self, news_list: list[dict]) -> list[DailySentiment]:
        """
        Analyze sentiment for all days.

        Args:
            news_list: List of dicts with date and content

        Returns:
            List of DailySentiment objects
        """
        sentiments = []

        for day_news in news_list:
            print(f"  Analyzing sentiment for {day_news['date']}...")
            try:
                result = self.service.analyze_sentiment(day_news["content"])

                sentiment = DailySentiment(
                    date=day_news["date"],
                    politics_sentiment=result.get("politics_score", 0.0),
                    fed_sentiment=result.get("fed_score", 0.0),
                    trader_sentiment=result.get("trader_score", 0.0),
                    bitcoin_sentiment=result.get("bitcoin_score", 0.0),
                    overall_sentiment=result.get("overall_score", 0.0),
                    raw_news=day_news["content"]
                )
            except Exception as e:
                print(f"  Warning: Failed to analyze sentiment for {day_news['date']}: {e}")
                sentiment = DailySentiment(
                    date=day_news["date"],
                    raw_news=day_news.get("content", "")
                )

            sentiments.append(sentiment)

        return sentiments
