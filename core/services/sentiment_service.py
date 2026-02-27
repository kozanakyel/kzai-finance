"""Core sentiment service — thin business-logic wrapper over ISentimentRepository."""
from __future__ import annotations

from datetime import date

from core.domain.entities import DailySentiment
from core.domain.repositories import ISentimentRepository


class SentimentService:
    def __init__(self, repository: ISentimentRepository) -> None:
        self.repository = repository

    async def get_sentiments(
        self,
        symbol: str,
        start_date: date,
        end_date: date,
    ) -> list[DailySentiment]:
        return await self.repository.fetch_range(symbol, start_date, end_date)

    async def save_sentiments(
        self,
        symbol: str,
        sentiments: list[DailySentiment],
    ) -> None:
        await self.repository.upsert_many(symbol, sentiments)
