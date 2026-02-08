"""
Perplexity API Service using official perplexityai library.
"""
from perplexity import Perplexity
from config.settings import settings


class PerplexityService:
    """Wrapper for Perplexity API using official perplexityai library."""

    def __init__(self):
        self.client = Perplexity(api_key=settings.perplexity_api_key)
        self.model = settings.perplexity_model

    def fetch_daily_news(self, date: str, asset: str = "BTC", context: str | None = None) -> str:
        """
        Fetch news for a specific date using chat completions.

        Args:
            date: Date in YYYY-MM-DD format
            asset: Base asset ticker (BTC, ETH, ...)
            context: Optional context to include (e.g., headlines)

        Returns:
            News content as string
        """
        prompt = f"""Date: {date}

Provide news for this date that could affect {asset} price:

1. **US Politics**: Top political news affecting financial markets
2. **Federal Reserve**: Fed announcements, rate decisions, member statements
3. **Crypto Traders**: Major trader opinions (Michael Saylor, etc.)
4. **{asset} News**: {asset}-specific news, ETF flows, adoption

For each item provide:
- Headline
- Brief 2-sentence summary
- Market impact: positive/negative/neutral

Be specific and factual. Include any major market-moving events."""

        if context:
            prompt = f"{prompt}\n\nContext headlines:\n{context}"

        response = self.client.chat.completions.create(
            messages=[{"role": "user", "content": prompt}],
            model=self.model
        )
        return response.choices[0].message.content

    def search_news(self, query: str, max_results: int = 5):
        """
        Search for news using Perplexity search API.

        Args:
            query: Search query
            max_results: Maximum results to return

        Returns:
            Search results
        """
        search = self.client.search.create(
            query=query,
            max_results=max_results
        )
        return search.results

    def query(self, prompt: str) -> str:
        """
        Send a general query to Perplexity.

        Args:
            prompt: Query text

        Returns:
            Response content
        """
        response = self.client.chat.completions.create(
            messages=[{"role": "user", "content": prompt}],
            model=self.model
        )
        return response.choices[0].message.content
