"""Sentiment agent powered by OpenAI chat completion."""
from __future__ import annotations

import json
from datetime import date

from core.domain.entities import DailySentiment, NewsItem
from core.domain.repositories import IDataStore
from infra.db.store import DataStore
from infra.llm.openai_service import OpenAIService
from utils.logger import get_logger


class SentimentAgent:
    def __init__(
        self,
        service: OpenAIService | None = None,
        store: IDataStore | None = None,
    ):
        self.service = service or OpenAIService()
        self.store = store or DataStore()
        self._logger = get_logger("ai.agents.sentiment")

    async def analyze_all(
        self,
        news_list: list[NewsItem],
        symbol: str = "BTCUSDT",
    ) -> list[DailySentiment]:
        if not news_list:
            return []

        dates = sorted({item.date for item in news_list})
        start_date, end_date = dates[0], dates[-1]

        cached = await self.store.fetch_sentiments(symbol, start_date, end_date)
        cached_by_date = {item.date: item for item in cached}
        missing_items = [item for item in news_list if item.date not in cached_by_date]

        if missing_items:
            self._logger.info(
                "cache_miss sentiments symbol=%s start=%s end=%s cached=%d missing=%d",
                symbol,
                start_date,
                end_date,
                len(cached),
                len(missing_items),
            )
            computed = [await self._analyze_one(item) for item in missing_items]
            await self.store.upsert_sentiments(symbol, computed)
            for sentiment in computed:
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

Return strict JSON with scores between -1 and 1:
{
  "politics_score": float,
  "fed_score": float,
  "trader_score": float,
  "bitcoin_score": float,
  "overall_score": float,
  "explanation": "short explanation"
}"""

    async def _analyze_one(self, item: NewsItem) -> DailySentiment:
        target_date: date = item.date
        news_text = item.content
        if not news_text or news_text.startswith("No news available"):
            return DailySentiment(date=target_date, raw_news=news_text)

        try:
            self._logger.info("llm_call openai date=%s", target_date)
            response = await self.service.create_chat_completion(
                system_prompt=self._build_system_prompt(),
                user_prompt=news_text,
                response_format={"type": "json_object"},
                temperature=0.3,
            )
            parsed = json.loads(response)
            return DailySentiment(
                date=target_date,
                politics_sentiment=parsed.get("politics_score", 0.0),
                fed_sentiment=parsed.get("fed_score", 0.0),
                trader_sentiment=parsed.get("trader_score", 0.0),
                bitcoin_sentiment=parsed.get("bitcoin_score", 0.0),
                overall_sentiment=parsed.get("overall_score", 0.0),
                raw_news=news_text,
                explanation=parsed.get("explanation", ""),
            )
        except Exception as exc:
            self._logger.warning("llm_error openai date=%s error=%s", target_date, exc)
            return DailySentiment(date=target_date, raw_news=news_text)

