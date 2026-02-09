"""PostgreSQL repository implementations."""
from __future__ import annotations

from datetime import date
from typing import Iterable

from sqlalchemy import and_, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from core.domain.entities import DailyPrice, DailySentiment, NewsItem
from core.domain.repositories import INewsRepository, IPriceRepository, ISentimentRepository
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
        return [
            DailyPrice(
                date=row.date,
                open=row.open,
                high=row.high,
                low=row.low,
                close=row.close,
                volume=row.volume,
                buy_volume=row.buy_volume,
                sell_volume=row.sell_volume,
                price_change_pct=row.price_change_pct,
                volatility=row.volatility,
                buy_sell_ratio=row.buy_sell_ratio,
            )
            for row in rows
        ]

    async def upsert_many(self, symbol: str, prices: Iterable[DailyPrice]) -> None:
        rows = [
            {
                "symbol": symbol,
                "date": price.date,
                "open": price.open,
                "high": price.high,
                "low": price.low,
                "close": price.close,
                "volume": price.volume,
                "buy_volume": price.buy_volume,
                "sell_volume": price.sell_volume,
                "price_change_pct": price.price_change_pct,
                "volatility": price.volatility,
                "buy_sell_ratio": price.buy_sell_ratio,
            }
            for price in prices
        ]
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
        return [NewsItem(date=row.date, content=row.content) for row in rows]

    async def upsert_many(self, symbol: str, news_items: Iterable[NewsItem]) -> None:
        rows = [
            {
                "symbol": symbol,
                "date": item.date,
                "content": item.content,
            }
            for item in news_items
        ]
        if not rows:
            return

        stmt = insert(NewsORM).values(rows)
        stmt = stmt.on_conflict_do_update(
            index_elements=[NewsORM.symbol, NewsORM.date],
            set_={"content": stmt.excluded.content},
        )
        await self._session.execute(stmt)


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
        return [
            DailySentiment(
                date=row.date,
                politics_sentiment=row.politics_sentiment,
                fed_sentiment=row.fed_sentiment,
                trader_sentiment=row.trader_sentiment,
                bitcoin_sentiment=row.bitcoin_sentiment,
                overall_sentiment=row.overall_sentiment,
                raw_news=row.raw_news,
                explanation=row.explanation,
            )
            for row in rows
        ]

    async def upsert_many(
        self,
        symbol: str,
        sentiments: Iterable[DailySentiment],
    ) -> None:
        rows = [
            {
                "symbol": symbol,
                "date": sentiment.date,
                "politics_sentiment": sentiment.politics_sentiment,
                "fed_sentiment": sentiment.fed_sentiment,
                "trader_sentiment": sentiment.trader_sentiment,
                "bitcoin_sentiment": sentiment.bitcoin_sentiment,
                "overall_sentiment": sentiment.overall_sentiment,
                "raw_news": sentiment.raw_news,
                "explanation": sentiment.explanation,
            }
            for sentiment in sentiments
        ]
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

