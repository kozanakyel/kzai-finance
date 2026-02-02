"""
News Agent - Fetches news using official perplexityai library.
"""
from datetime import date, timedelta
from services.perplexity_service import PerplexityService


class NewsAgent:
    """Agent for fetching news data from Perplexity."""

    def __init__(self):
        self.service = PerplexityService()

    def fetch_weekly_news(self, end_date: date, days: int = 7) -> list[dict]:
        """
        Fetch news for each day in the date range.

        Uses Perplexity chat.completions.create() with sonar model.

        Args:
            end_date: End date of the range
            days: Number of days to fetch (default: 7)

        Returns:
            List of dicts with date and content
        """
        news_list = []
        current = end_date - timedelta(days=days - 1)

        while current <= end_date:
            print(f"  Fetching news for {current}...")
            try:
                # Uses official perplexityai library
                content = self.service.fetch_daily_news(current.isoformat())
                news_list.append({
                    "date": current,
                    "content": content
                })
            except Exception as e:
                print(f"  Warning: Failed to fetch news for {current}: {e}")
                news_list.append({
                    "date": current,
                    "content": f"No news available for {current}"
                })
            current += timedelta(days=1)

        return news_list
