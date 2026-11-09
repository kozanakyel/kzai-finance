"""Sentiment agent — analyzes crypto news sentiment via SentimentLLMService."""

from __future__ import annotations

from datetime import date
from functools import partial

from app.config.ai_settings import AI_SETTINGS
from app.infra.services.tracing import traceable
from app.market.models import DailySentiment, NewsItem
from app.market.ports import IMarketStore
from app.market.sentiment.newspaper_sentiment_prompt import (
    build_newspaper_sentiment_prompt,
)
from app.market.sentiment.sentiment_llm_service import SentimentLLMService
from app.shared.concurrency import gather_bounded
from app.shared.logger import get_logger
from app.shared.symbols import symbol_to_asset

logger = get_logger("ai.market.news.sentiment")


class SentimentAgent:
    def __init__(
        self,
        sentiment_llm_service: SentimentLLMService | None = None,
        store: IMarketStore | None = None,
        # Backward-compat: raw service kwarg wires into SentimentLLMService
        service=None,
    ):
        if service is not None and sentiment_llm_service is None:
            # Create fresh config so we don't mutate the AI_SETTINGS singleton
            from app.config.ai_settings import AI_SETTINGS, LLMModelServiceConfig

            cfg = AI_SETTINGS.SENTIMENT_SERVICE_CONFIG
            self.sentiment_llm_service = SentimentLLMService(
                config=LLMModelServiceConfig(
                    service=service,
                    system_prompt=cfg.system_prompt,
                    model=cfg.model,
                    max_tokens=cfg.max_tokens,
                    response_format=cfg.response_format,
                    reasoning_effort=cfg.reasoning_effort,
                )
            )
        else:
            self.sentiment_llm_service = sentiment_llm_service or SentimentLLMService()
        if store is None:
            from app.infra.db.store import DataStore
            store = DataStore()
        self.store = store

    @traceable(
        run_type="chain",
        name="sentiment_agent",
        tags=["sentiment_agent"],
        metadata={"version": "1.0"},
    )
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
            logger.info(
                {
                    "message": "cache_miss sentiments",
                    "symbol": symbol,
                    "cached": len(cached),
                    "missing": len(missing_items),
                }
            )
            computed = await gather_bounded(
                [partial(self._analyze_one, item, symbol) for item in missing_items],
                limit=AI_SETTINGS.LLM_CONCURRENCY_LIMIT,
            )
            await self.store.upsert_sentiments(symbol, computed)
            for sentiment in computed:
                cached_by_date[sentiment.date] = sentiment
        else:
            logger.info(
                {
                    "message": "cache_hit sentiments",
                    "symbol": symbol,
                    "count": len(cached),
                }
            )

        result = [cached_by_date[dt] for dt in sorted(cached_by_date)]
        logger.info({"message": "analyze_all_done", "response": f"items={len(result)}", "ai_service": "SentimentAgent"})
        return result

    async def _analyze_one(self, item: NewsItem, symbol: str = "BTCUSDT") -> DailySentiment:
        target_date: date = item.date
        news_text = item.content
        if not news_text or news_text.startswith("No news available"):
            return DailySentiment(date=target_date, raw_news=news_text)

        try:
            prompt = build_newspaper_sentiment_prompt(symbol_to_asset(symbol), symbol, news_text)
            response = await self.sentiment_llm_service.execute(prompt=prompt)
            return DailySentiment(
                date=target_date,
                politics_sentiment=response.politics_score,
                fed_sentiment=response.fed_score,
                trader_sentiment=response.trader_score,
                asset_sentiment=response.asset_score,
                overall_sentiment=response.overall_score,
                raw_news=news_text,
                explanation=response.explanation,
            )
        except Exception as exc:
            logger.warning(
                {
                    "message": "llm_error sentiment",
                    "date": str(target_date),
                    "error": str(exc),
                }
            )
            return DailySentiment(date=target_date, raw_news=news_text)
