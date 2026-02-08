"""
News Agent - Fetches news using official perplexityai library.
"""
from datetime import date, timedelta
from services.crypto_news_service import CryptoNewsService
from services.perplexity_service import PerplexityService


class NewsAgent:
    """Agent for fetching news data from Perplexity."""

    def __init__(
        self,
        news_service: CryptoNewsService | None = None,
        perplexity_service: PerplexityService | None = None,
    ):
        self.news_service = news_service or CryptoNewsService()
        self.perplexity_service = perplexity_service or PerplexityService()

    def fetch_news_range(self, end_date: date, days: int = 7, asset: str = "BTC") -> list[dict]:
        """
        Fetch news for each day in the date range.

        Uses both cryptocurrency.cv archive data and Perplexity summaries.

        Args:
            end_date: End date of the range
            days: Number of days to fetch (default: 7)
            asset: Base asset ticker (BTC, ETH, ...)

        Returns:
            List of dicts with date and content
        """
        news_list = []
        current = end_date - timedelta(days=days - 1)

        while current <= end_date:
            print(f"  Fetching news for {current}...")
            try:
                articles = self.news_service.fetch_daily_news(current, ticker=asset)
                article_text = self._format_articles(articles)
                summary = self.perplexity_service.fetch_daily_news(
                    current.isoformat(),
                    asset=asset,
                    context=article_text
                )
                content = self._combine_content(summary, article_text)
                news_list.append({
                    "date": current,
                    "content": content,
                    "articles": articles,
                    "summary": summary,
                })
            except Exception as e:
                print(f"  Warning: Failed to fetch news for {current}: {e}")
                news_list.append({
                    "date": current,
                    "content": f"No news available for {current}"
                })
            current += timedelta(days=1)

        return news_list

    @staticmethod
    def _format_articles(articles: list) -> str:
        if not articles:
            return ""
        lines = []
        for article in articles:
            summary = f" - {article.summary}" if article.summary else ""
            lines.append(f"* {article.title}{summary} ({article.source})")
        return "\n".join(lines)

    @staticmethod
    def _combine_content(summary: str, article_text: str) -> str:
        if article_text:
            return f"{summary}\n\nDaily Headlines:\n{article_text}"
        return summary
