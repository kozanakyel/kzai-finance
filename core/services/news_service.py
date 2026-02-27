"""Core news service — thin business-logic wrapper over INewsRepository."""
from __future__ import annotations

from datetime import date

from core.domain.entities import NewsItem
from core.domain.repositories import INewsRepository


class NewsService:
    def __init__(self, repository: INewsRepository) -> None:
        self.repository = repository

    async def get_news(
        self,
        symbol: str,
        start_date: date,
        end_date: date,
    ) -> list[NewsItem]:
        return await self.repository.fetch_range(symbol, start_date, end_date)

    async def save_news(self, symbol: str, items: list[NewsItem]) -> None:
        await self.repository.upsert_many(symbol, items)
