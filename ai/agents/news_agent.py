"""News agent — fetches day-by-day market-impact summaries via NewsLLMService."""

from __future__ import annotations

import json
from datetime import date, timedelta
from functools import partial

from langsmith import traceable

from ai.config.ai_settings import AI_SETTINGS
from ai.prompts.crypto.news_prompt import build_news_user_prompt
from ai.services.crypto.news_llm_service import NewsLLMService
from core.domain.entities import NewsItem
from core.domain.repositories import IDataStore
from infra.db.store import DataStore
from infra.libs.logger import get_logger
from utils.concurrency import gather_bounded

logger = get_logger("ai.agents.news")


class NewsAgent:
    def __init__(
        self,
        news_llm_service: NewsLLMService | None = None,
        store: IDataStore | None = None,
        # Backward-compat: perplexity_service kwarg wires raw service into NewsLLMService
        perplexity_service=None,
    ):
        if perplexity_service is not None and news_llm_service is None:
            # Create fresh config so we don't mutate the AI_SETTINGS singleton
            from ai.config.ai_settings import AI_SETTINGS, LLMModelServiceConfig

            cfg = AI_SETTINGS.NEWS_SERVICE_CONFIG
            self.news_llm_service = NewsLLMService(
                config=LLMModelServiceConfig(
                    service=perplexity_service,
                    system_prompt=cfg.system_prompt,
                    model=cfg.model,
                    max_tokens=cfg.max_tokens,
                    response_format=cfg.response_format,
                )
            )
        else:
            self.news_llm_service = news_llm_service or NewsLLMService()
        self.store = store or DataStore()

    @traceable(
        run_type="chain",
        name="news_agent",
        tags=["news_agent"],
        metadata={"version": "1.0"},
    )
    async def fetch_news_range(
        self,
        end_date: date,
        days: int = 7,
        asset: str = "BTC",
        symbol: str = "BTCUSDT",
    ) -> list[NewsItem]:
        start_date = end_date - timedelta(days=days - 1)
        cached = await self.store.fetch_news(symbol, start_date, end_date)
        cached_by_date = {item.date: item for item in cached}

        missing_dates = [
            start_date + timedelta(days=i)
            for i in range(days)
            if (start_date + timedelta(days=i)) not in cached_by_date
        ]

        if not missing_dates:
            logger.info(
                {
                    "message": "cache_hit news",
                    "symbol": symbol,
                    "start": str(start_date),
                    "end": str(end_date),
                    "count": len(cached),
                }
            )
            result = [cached_by_date[dt] for dt in sorted(cached_by_date)]
            logger.info({"message": "fetch_news_range_done", "response": f"items={len(result)}", "ai_service": "NewsAgent"})
            return result

        logger.info(
            {
                "message": "cache_miss news",
                "symbol": symbol,
                "cached": len(cached),
                "missing": len(missing_dates),
            }
        )
        fetched_items = await gather_bounded(
            [
                partial(self._fetch_one, target_date, asset)
                for target_date in missing_dates
            ],
            limit=AI_SETTINGS.LLM_CONCURRENCY_LIMIT,
        )
        await self.store.upsert_news(symbol, fetched_items)
        for item in fetched_items:
            cached_by_date[item.date] = item
        result = [cached_by_date[dt] for dt in sorted(cached_by_date)]
        logger.info({"message": "fetch_news_range_done", "response": f"items={len(result)}", "ai_service": "NewsAgent"})
        return result

    async def _fetch_one(self, target_date: date, asset: str) -> NewsItem:
        try:
            prompt = build_news_user_prompt(target_date.isoformat(), asset)
            summary = await self.news_llm_service.execute(prompt=prompt)
            return NewsItem(date=target_date, content=summary)
        except Exception as exc:
            logger.warning(
                {
                    "message": "llm_error news",
                    "date": str(target_date),
                    "error": str(exc),
                }
            )
            return NewsItem(
                date=target_date, content=f"No news available for {target_date}"
            )
