"""Core price service — thin business-logic wrapper over IPriceRepository."""
from __future__ import annotations

from datetime import date

from core.domain.entities import DailyPrice
from core.domain.repositories import IPriceRepository


class PriceService:
    def __init__(self, repository: IPriceRepository) -> None:
        self.repository = repository

    async def get_prices(
        self,
        symbol: str,
        start_date: date,
        end_date: date,
    ) -> list[DailyPrice]:
        return await self.repository.fetch_range(symbol, start_date, end_date)

    async def save_prices(self, symbol: str, prices: list[DailyPrice]) -> None:
        await self.repository.upsert_many(symbol, prices)
