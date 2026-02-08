"""
Sentiment Agent - Analyzes sentiment of news data using OpenAI.
"""
import asyncio
import json
from datetime import date
from services.openai_service import OpenAIService
from models.schemas import DailySentiment
from storage.store import DataStore
from utils.logger import get_logger


class SentimentAgent:
    """Agent for analyzing sentiment of news data."""

    def __init__(
        self,
        service: OpenAIService | None = None,
        store: DataStore | None = None,
    ):
        self.service = service or OpenAIService()
        self.store = store or DataStore()
        self._logger = get_logger("agents.sentiment")

    async def analyze_all(self, news_list: list[dict], symbol: str = "BTCUSDT") -> list[DailySentiment]:
        """
        Analyze sentiment for all days.

        Args:
            news_list: List of dicts with date and content

        Returns:
            List of DailySentiment objects
        """
        if not news_list:
            return []

        dates = sorted({item["date"] for item in news_list})
        start_date = dates[0]
        end_date = dates[-1]

        cached = await self.store.fetch_sentiments(symbol, start_date, end_date)
        cached_by_date = {s.date: s for s in cached}

        missing_items = [item for item in news_list if item["date"] not in cached_by_date]
        if missing_items:
            self._logger.info(
                "cache_miss sentiments symbol=%s start=%s end=%s cached=%d missing=%d",
                symbol,
                start_date,
                end_date,
                len(cached),
                len(missing_items),
            )
            new_sentiments = await self._analyze_missing(missing_items)
            await self.store.upsert_sentiments(symbol, new_sentiments)
            for sentiment in new_sentiments:
                cached_by_date[sentiment.date] = sentiment
        else:
            self._logger.info(
                "cache_hit sentiments symbol=%s start=%s end=%s count=%d",
                symbol,
                start_date,
                end_date,
                len(cached),
            )

        return [cached_by_date[dt] for dt in sorted(cached_by_date)]

    @staticmethod
    def _build_system_prompt() -> str:
        return """You are a financial sentiment analyst specializing in cryptocurrency markets.

Analyze the provided news text and return a JSON object with sentiment scores.
Each score should be between -1.0 (very bearish/negative) and 1.0 (very bullish/positive).

Return exactly this JSON structure:
{
    "politics_score": <float between -1.0 and 1.0>,
    "fed_score": <float between -1.0 and 1.0>,
    "trader_score": <float between -1.0 and 1.0>,
    "bitcoin_score": <float between -1.0 and 1.0>,
    "overall_score": <float between -1.0 and 1.0>,
    "explanation": "<brief 1-2 sentence explanation of the overall sentiment>"
}

Scoring guide:
- -1.0 to -0.5: Very bearish (bad news for Bitcoin)
- -0.5 to -0.1: Somewhat bearish
- -0.1 to 0.1: Neutral
- 0.1 to 0.5: Somewhat bullish
- 0.5 to 1.0: Very bullish (good news for Bitcoin)

Focus on how each category of news would impact Bitcoin price."""

    async def _analyze_missing(self, news_items: list[dict]) -> list[DailySentiment]:
        async def _analyze_one(item: dict) -> DailySentiment:
            target_date: date = item["date"]
            news_text = item.get("content", "")
            print(f"  Analyzing sentiment for {target_date}...")
            if not news_text or news_text.startswith("No news available"):
                self._logger.info("skip_sentiment date=%s reason=no_news", target_date)
                return DailySentiment(date=target_date, raw_news=news_text)
            try:
                messages = [
                    {"role": "system", "content": self._build_system_prompt()},
                    {"role": "user", "content": news_text},
                ]
                self._logger.info("llm_call openai date=%s", target_date)
                response = await asyncio.to_thread(
                    self.service.chat,
                    messages,
                    {"type": "json_object"},
                    0.3,
                )
                result = json.loads(response)
                return DailySentiment(
                    date=target_date,
                    politics_sentiment=result.get("politics_score", 0.0),
                    fed_sentiment=result.get("fed_score", 0.0),
                    trader_sentiment=result.get("trader_score", 0.0),
                    bitcoin_sentiment=result.get("bitcoin_score", 0.0),
                    overall_sentiment=result.get("overall_score", 0.0),
                    raw_news=news_text,
                    explanation=result.get("explanation", ""),
                )
            except Exception as e:
                print(f"  Warning: Failed to analyze sentiment for {target_date}: {e}")
                return DailySentiment(date=target_date, raw_news=news_text)

        return await asyncio.gather(*[_analyze_one(item) for item in news_items])
