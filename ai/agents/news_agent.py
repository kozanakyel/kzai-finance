"""News agent for day-by-day market-impact summaries."""
from __future__ import annotations

import asyncio
from datetime import date, timedelta

from core.domain.entities import NewsItem
from core.domain.repositories import IDataStore
from infra.db.store import DataStore
from infra.llm.perplexity_service import PerplexityService
from utils.logger import get_logger


class NewsAgent:
    def __init__(
        self,
        perplexity_service: PerplexityService | None = None,
        store: IDataStore | None = None,
    ):
        self.perplexity_service = perplexity_service or PerplexityService()
        self.store = store or DataStore()
        self._logger = get_logger("ai.agents.news")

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
            self._logger.info(
                "cache_hit news symbol=%s start=%s end=%s count=%d",
                symbol,
                start_date,
                end_date,
                len(cached),
            )
            return [cached_by_date[dt] for dt in sorted(cached_by_date)]

        self._logger.info(
            "cache_miss news symbol=%s start=%s end=%s cached=%d missing=%d",
            symbol,
            start_date,
            end_date,
            len(cached),
            len(missing_dates),
        )
        fetched_items = await asyncio.gather(
            *[self._fetch_one(target_date, asset) for target_date in missing_dates]
        )
        await self.store.upsert_news(symbol, fetched_items)
        for item in fetched_items:
            cached_by_date[item.date] = item
        return [cached_by_date[dt] for dt in sorted(cached_by_date)]

    @staticmethod
    def _build_prompt(target_date: date, asset: str) -> str:
        return f"""Date: {target_date.isoformat()}
Asset: {asset}

Provide concise daily news that could affect {asset} price:
1. US politics and macro policy updates
2. Federal Reserve decisions or commentary
3. Influential trader/institution positioning
4. {asset}-specific adoption/regulatory/market updates

For each item include headline, short summary, and expected market impact."""

    async def _fetch_one(self, target_date: date, asset: str) -> NewsItem:
        prompt = self._build_prompt(target_date, asset)
        try:
            self._logger.info("llm_call perplexity date=%s asset=%s", target_date, asset)
            summary = await self.perplexity_service.create_chat_completion(
                system_prompt="You are a factual crypto market research assistant.",
                user_prompt=prompt,
            )
            return NewsItem(date=target_date, content=summary)
        except Exception as exc:
            self._logger.warning("llm_error perplexity date=%s error=%s", target_date, exc)
            return NewsItem(date=target_date, content=f"No news available for {target_date}")
