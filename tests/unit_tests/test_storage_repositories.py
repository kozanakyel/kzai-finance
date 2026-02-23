from __future__ import annotations

from datetime import timedelta
from uuid import uuid4

import pytest
from sqlalchemy import delete

from core.domain.entities import NewsItem
from infra.db.models import NewsORM, PriceORM, SentimentORM
from infra.db.uow import SqlAlchemyUnitOfWork


@pytest.mark.asyncio
async def test_repositories_map_rows_and_execute_real_upserts(real_market_snapshot):
    prices = real_market_snapshot["prices"]
    news = real_market_snapshot["news"]
    sentiments = real_market_snapshot["sentiments"]
    base_date = real_market_snapshot["end_date"]
    symbol = f"T{uuid4().hex[:10].upper()}USDT"

    selected_price = prices[-1].model_copy()
    selected_price.date = base_date
    selected_news = NewsItem(date=base_date, content=news[-1].content)
    selected_sentiment = sentiments[-1].model_copy()
    selected_sentiment.date = base_date

    try:
        async with SqlAlchemyUnitOfWork() as uow:
            assert uow.prices is not None
            assert uow.news is not None
            assert uow.sentiments is not None
            await uow.prices.upsert_many(symbol, [selected_price])
            await uow.news.upsert_many(symbol, [selected_news])
            await uow.sentiments.upsert_many(symbol, [selected_sentiment])

        async with SqlAlchemyUnitOfWork() as uow:
            assert uow.prices is not None
            assert uow.news is not None
            assert uow.sentiments is not None
            fetched_prices = await uow.prices.fetch_range(symbol, base_date, base_date)
            fetched_news = await uow.news.fetch_range(symbol, base_date, base_date)
            fetched_sentiments = await uow.sentiments.fetch_range(symbol, base_date, base_date)

        assert fetched_prices == [selected_price]
        assert fetched_news == [selected_news]
        assert fetched_sentiments == [selected_sentiment]
    finally:
        async with SqlAlchemyUnitOfWork() as uow:
            assert uow.session is not None
            await uow.session.execute(delete(PriceORM).where(PriceORM.symbol == symbol))
            await uow.session.execute(delete(NewsORM).where(NewsORM.symbol == symbol))
            await uow.session.execute(delete(SentimentORM).where(SentimentORM.symbol == symbol))


@pytest.mark.asyncio
async def test_uow_commits_on_success_and_rolls_back_on_failure(real_market_snapshot):
    content = real_market_snapshot["news"][-1].content
    commit_symbol = f"T{uuid4().hex[:10].upper()}USDT"
    rollback_symbol = f"T{uuid4().hex[:10].upper()}USDT"
    commit_date = real_market_snapshot["end_date"] - timedelta(days=1)
    rollback_date = real_market_snapshot["end_date"]

    try:
        async with SqlAlchemyUnitOfWork() as uow:
            assert uow.news is not None
            await uow.news.upsert_many(
                commit_symbol,
                [NewsItem(date=commit_date, content=content)],
            )

        with pytest.raises(RuntimeError):
            async with SqlAlchemyUnitOfWork() as uow:
                assert uow.news is not None
                await uow.news.upsert_many(
                    rollback_symbol,
                    [NewsItem(date=rollback_date, content=content)],
                )
                raise RuntimeError("forced rollback")

        async with SqlAlchemyUnitOfWork() as uow:
            assert uow.news is not None
            committed = await uow.news.fetch_range(commit_symbol, commit_date, commit_date)
            rolled_back = await uow.news.fetch_range(rollback_symbol, rollback_date, rollback_date)

        assert len(committed) == 1
        assert committed[0].content == content
        assert rolled_back == []
    finally:
        async with SqlAlchemyUnitOfWork() as uow:
            assert uow.session is not None
            await uow.session.execute(delete(NewsORM).where(NewsORM.symbol == commit_symbol))
            await uow.session.execute(delete(NewsORM).where(NewsORM.symbol == rollback_symbol))
