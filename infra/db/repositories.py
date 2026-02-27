"""PostgreSQL repository implementations."""
from __future__ import annotations

from datetime import date
from typing import Iterable

from sqlalchemy import and_, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from core.domain.entities import DailyPrice, DailySentiment, NewsItem
from core.domain.repositories import INewsRepository, IPriceRepository, ISentimentRepository
from core.exceptions.errors import NotFoundError
from infra.db.mappers import news_mapper, price_mapper, sentiment_mapper
from infra.db.models import NewsORM, PriceORM, SentimentORM


class PriceRepository(IPriceRepository):
    def __init__(self, session: AsyncSession):
        self._session = session

    async def fetch_range(
        self,
        symbol: str,
        start_date: date,
        end_date: date,
    ) -> list[DailyPrice]:
        stmt = (
            select(PriceORM)
            .where(
                and_(
                    PriceORM.symbol == symbol,
                    PriceORM.date >= start_date,
                    PriceORM.date <= end_date,
                )
            )
            .order_by(PriceORM.date.asc())
        )
        result = await self._session.execute(stmt)
        rows = result.scalars().all()
        return [price_mapper.orm_to_domain(row) for row in rows]

    async def upsert_many(self, symbol: str, prices: Iterable[DailyPrice]) -> None:
        rows = [price_mapper.domain_to_orm_dict(symbol, price) for price in prices]
        if not rows:
            return

        stmt = insert(PriceORM).values(rows)
        stmt = stmt.on_conflict_do_update(
            index_elements=[PriceORM.symbol, PriceORM.date],
            set_={
                "open": stmt.excluded.open,
                "high": stmt.excluded.high,
                "low": stmt.excluded.low,
                "close": stmt.excluded.close,
                "volume": stmt.excluded.volume,
                "buy_volume": stmt.excluded.buy_volume,
                "sell_volume": stmt.excluded.sell_volume,
                "price_change_pct": stmt.excluded.price_change_pct,
                "volatility": stmt.excluded.volatility,
                "buy_sell_ratio": stmt.excluded.buy_sell_ratio,
            },
        )
        await self._session.execute(stmt)

    async def fetch_by_date(self, symbol: str, target_date: date) -> DailyPrice | None:
        stmt = select(PriceORM).where(
            and_(PriceORM.symbol == symbol, PriceORM.date == target_date)
        )
        result = await self._session.execute(stmt)
        row = result.scalars().first()
        return price_mapper.orm_to_domain(row) if row else None

    async def fetch_latest(self, symbol: str) -> DailyPrice | None:
        stmt = (
            select(PriceORM)
            .where(PriceORM.symbol == symbol)
            .order_by(PriceORM.date.desc())
            .limit(1)
        )
        result = await self._session.execute(stmt)
        row = result.scalars().first()
        return price_mapper.orm_to_domain(row) if row else None

    async def fetch_all(self, symbol: str) -> list[DailyPrice]:
        stmt = (
            select(PriceORM)
            .where(PriceORM.symbol == symbol)
            .order_by(PriceORM.date.asc())
        )
        result = await self._session.execute(stmt)
        return [price_mapper.orm_to_domain(r) for r in result.scalars().all()]

    async def delete_by_date(self, symbol: str, target_date: date) -> None:
        stmt = select(PriceORM).where(
            and_(PriceORM.symbol == symbol, PriceORM.date == target_date)
        )
        result = await self._session.execute(stmt)
        row = result.scalars().first()
        if row is None:
            raise NotFoundError(f"Price not found: {symbol}/{target_date}")
        await self._session.delete(row)
        await self._session.flush()


class NewsRepository(INewsRepository):
    def __init__(self, session: AsyncSession):
        self._session = session

    async def fetch_range(
        self,
        symbol: str,
        start_date: date,
        end_date: date,
    ) -> list[NewsItem]:
        stmt = (
            select(NewsORM)
            .where(
                and_(
                    NewsORM.symbol == symbol,
                    NewsORM.date >= start_date,
                    NewsORM.date <= end_date,
                )
            )
            .order_by(NewsORM.date.asc())
        )
        result = await self._session.execute(stmt)
        rows = result.scalars().all()
        return [news_mapper.orm_to_domain(row) for row in rows]

    async def upsert_many(self, symbol: str, news_items: Iterable[NewsItem]) -> None:
        rows = [news_mapper.domain_to_orm_dict(symbol, item) for item in news_items]
        if not rows:
            return

        stmt = insert(NewsORM).values(rows)
        stmt = stmt.on_conflict_do_update(
            index_elements=[NewsORM.symbol, NewsORM.date],
            set_={"content": stmt.excluded.content},
        )
        await self._session.execute(stmt)

    async def fetch_by_date(self, symbol: str, target_date: date) -> NewsItem | None:
        stmt = select(NewsORM).where(
            and_(NewsORM.symbol == symbol, NewsORM.date == target_date)
        )
        result = await self._session.execute(stmt)
        row = result.scalars().first()
        return news_mapper.orm_to_domain(row) if row else None

    async def fetch_latest(self, symbol: str) -> NewsItem | None:
        stmt = (
            select(NewsORM)
            .where(NewsORM.symbol == symbol)
            .order_by(NewsORM.date.desc())
            .limit(1)
        )
        result = await self._session.execute(stmt)
        row = result.scalars().first()
        return news_mapper.orm_to_domain(row) if row else None

    async def fetch_all(self, symbol: str) -> list[NewsItem]:
        stmt = (
            select(NewsORM)
            .where(NewsORM.symbol == symbol)
            .order_by(NewsORM.date.asc())
        )
        result = await self._session.execute(stmt)
        return [news_mapper.orm_to_domain(r) for r in result.scalars().all()]

    async def delete_by_date(self, symbol: str, target_date: date) -> None:
        stmt = select(NewsORM).where(
            and_(NewsORM.symbol == symbol, NewsORM.date == target_date)
        )
        result = await self._session.execute(stmt)
        row = result.scalars().first()
        if row is None:
            raise NotFoundError(f"News not found: {symbol}/{target_date}")
        await self._session.delete(row)
        await self._session.flush()


class SentimentRepository(ISentimentRepository):
    def __init__(self, session: AsyncSession):
        self._session = session

    async def fetch_range(
        self,
        symbol: str,
        start_date: date,
        end_date: date,
    ) -> list[DailySentiment]:
        stmt = (
            select(SentimentORM)
            .where(
                and_(
                    SentimentORM.symbol == symbol,
                    SentimentORM.date >= start_date,
                    SentimentORM.date <= end_date,
                )
            )
            .order_by(SentimentORM.date.asc())
        )
        result = await self._session.execute(stmt)
        rows = result.scalars().all()
        return [sentiment_mapper.orm_to_domain(row) for row in rows]

    async def upsert_many(
        self,
        symbol: str,
        sentiments: Iterable[DailySentiment],
    ) -> None:
        rows = [sentiment_mapper.domain_to_orm_dict(symbol, s) for s in sentiments]
        if not rows:
            return

        stmt = insert(SentimentORM).values(rows)
        stmt = stmt.on_conflict_do_update(
            index_elements=[SentimentORM.symbol, SentimentORM.date],
            set_={
                "politics_sentiment": stmt.excluded.politics_sentiment,
                "fed_sentiment": stmt.excluded.fed_sentiment,
                "trader_sentiment": stmt.excluded.trader_sentiment,
                "bitcoin_sentiment": stmt.excluded.bitcoin_sentiment,
                "overall_sentiment": stmt.excluded.overall_sentiment,
                "raw_news": stmt.excluded.raw_news,
                "explanation": stmt.excluded.explanation,
            },
        )
        await self._session.execute(stmt)

    async def fetch_by_date(self, symbol: str, target_date: date) -> DailySentiment | None:
        stmt = select(SentimentORM).where(
            and_(SentimentORM.symbol == symbol, SentimentORM.date == target_date)
        )
        result = await self._session.execute(stmt)
        row = result.scalars().first()
        return sentiment_mapper.orm_to_domain(row) if row else None

    async def fetch_latest(self, symbol: str) -> DailySentiment | None:
        stmt = (
            select(SentimentORM)
            .where(SentimentORM.symbol == symbol)
            .order_by(SentimentORM.date.desc())
            .limit(1)
        )
        result = await self._session.execute(stmt)
        row = result.scalars().first()
        return sentiment_mapper.orm_to_domain(row) if row else None

    async def fetch_all(self, symbol: str) -> list[DailySentiment]:
        stmt = (
            select(SentimentORM)
            .where(SentimentORM.symbol == symbol)
            .order_by(SentimentORM.date.asc())
        )
        result = await self._session.execute(stmt)
        return [sentiment_mapper.orm_to_domain(r) for r in result.scalars().all()]

    async def delete_by_date(self, symbol: str, target_date: date) -> None:
        stmt = select(SentimentORM).where(
            and_(SentimentORM.symbol == symbol, SentimentORM.date == target_date)
        )
        result = await self._session.execute(stmt)
        row = result.scalars().first()
        if row is None:
            raise NotFoundError(f"Sentiment not found: {symbol}/{target_date}")
        await self._session.delete(row)
        await self._session.flush()
