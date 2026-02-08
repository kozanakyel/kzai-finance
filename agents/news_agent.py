"""
News Agent - Fetches news using official perplexityai library.
"""
import asyncio
from datetime import date, timedelta
from services.perplexity_service import PerplexityService
from storage.store import DataStore
from utils.logger import get_logger


class NewsAgent:
    """Agent for fetching news data from Perplexity."""

    def __init__(
        self,
        perplexity_service: PerplexityService | None = None,
        store: DataStore | None = None,
    ):
        self.perplexity_service = perplexity_service or PerplexityService()
        self.store = store or DataStore()
        self._logger = get_logger("agents.news")

    async def fetch_news_range(
        self,
        end_date: date,
        days: int = 7,
        asset: str = "BTC",
        symbol: str = "BTCUSDT",
    ) -> list[dict]:
        """
        Fetch news for each day in the date range.

        Uses Perplexity summaries only.

        Args:
            end_date: End date of the range
            days: Number of days to fetch (default: 7)
            asset: Base asset ticker (BTC, ETH, ...)

        Returns:
            List of dicts with date and content
        """
        start_date = end_date - timedelta(days=days - 1)
        cached = await self.store.fetch_news(symbol, start_date, end_date)
        cached_by_date = {item["date"]: item for item in cached}

        missing_dates = [
            start_date + timedelta(days=i)
            for i in range(days)
            if (start_date + timedelta(days=i)) not in cached_by_date
        ]

        if missing_dates:
            self._logger.info(
                "cache_miss news symbol=%s start=%s end=%s cached=%d missing=%d",
                symbol,
                start_date,
                end_date,
                len(cached),
                len(missing_dates),
            )
            results = await self._fetch_missing(missing_dates, asset)
            await self.store.upsert_news(symbol, results)
            for item in results:
                cached_by_date[item["date"]] = item
        else:
            self._logger.info(
                "cache_hit news symbol=%s start=%s end=%s count=%d",
                symbol,
                start_date,
                end_date,
                len(cached),
            )

        return [cached_by_date[dt] for dt in sorted(cached_by_date)]

    @staticmethod
    def _build_prompt(target_date: date, asset: str) -> str:
        return f"""Date: {target_date.isoformat()}
Asset: {asset}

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

    async def _fetch_missing(self, dates: list[date], asset: str) -> list[dict]:
        async def _fetch_one(target: date) -> dict:
            print(f"  Fetching news for {target}...")
            try:
                prompt = self._build_prompt(target, asset)
                self._logger.info("llm_call perplexity date=%s asset=%s", target, asset)
                summary = await asyncio.to_thread(
                    self.perplexity_service.chat,
                    [{"role": "user", "content": prompt}],
                )
                return {"date": target, "content": summary}
            except Exception as e:
                print(f"  Warning: Failed to fetch news for {target}: {e}")
                return {"date": target, "content": f"No news available for {target}"}

        return await asyncio.gather(*[_fetch_one(dt) for dt in dates])
