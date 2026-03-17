from __future__ import annotations

from datetime import date, timedelta
from uuid import uuid4

import pytest
from sqlalchemy import delete

from core.domain.entities import DailyPrice, DailySentiment, NewsItem
from core.exceptions.errors import NotFoundError
from infra.db.models import NewsORM, PriceORM, SentimentORM
from infra.db.uow import SqlAlchemyUnitOfWork


# ---------------------------------------------------------------------------
# Legacy UoW tests (require real_market_snapshot — skips if LLM keys absent)
# ---------------------------------------------------------------------------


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
            assert uow.vectors is not None
            await uow.prices.upsert_many(symbol, [selected_price])
            await uow.news.upsert_many(symbol, [selected_news])
            await uow.sentiments.upsert_many(symbol, [selected_sentiment])

        async with SqlAlchemyUnitOfWork() as uow:
            assert uow.prices is not None
            assert uow.news is not None
            assert uow.sentiments is not None
            fetched_prices = await uow.prices.fetch_range(symbol, base_date, base_date)
            fetched_news = await uow.news.fetch_range(symbol, base_date, base_date)
            fetched_sentiments = await uow.sentiments.fetch_range(
                symbol, base_date, base_date
            )

        assert fetched_prices == [selected_price]
        assert fetched_news == [selected_news]
        assert fetched_sentiments == [selected_sentiment]
    finally:
        async with SqlAlchemyUnitOfWork() as uow:
            assert uow.session is not None
            await uow.session.execute(delete(PriceORM).where(PriceORM.symbol == symbol))
            await uow.session.execute(delete(NewsORM).where(NewsORM.symbol == symbol))
            await uow.session.execute(
                delete(SentimentORM).where(SentimentORM.symbol == symbol)
            )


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
            committed = await uow.news.fetch_range(
                commit_symbol, commit_date, commit_date
            )
            rolled_back = await uow.news.fetch_range(
                rollback_symbol, rollback_date, rollback_date
            )

        assert len(committed) == 1
        assert committed[0].content == content
        assert rolled_back == []
    finally:
        async with SqlAlchemyUnitOfWork() as uow:
            assert uow.session is not None
            await uow.session.execute(
                delete(NewsORM).where(NewsORM.symbol == commit_symbol)
            )
            await uow.session.execute(
                delete(NewsORM).where(NewsORM.symbol == rollback_symbol)
            )


# ---------------------------------------------------------------------------
# New per-repo fixture tests (use db_session — skips gracefully if DB absent)
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_uow_has_vectors_attribute():
    """Verify UoW exposes vectors repository after __aenter__."""
    from infra.db.vector_repository import VectorStoreRepository

    async with SqlAlchemyUnitOfWork() as uow:
        assert uow.vectors is not None
        assert isinstance(uow.vectors, VectorStoreRepository)


@pytest.mark.asyncio
async def test_price_repo_fetch_by_date_returns_none_for_missing(price_repo):
    result = await price_repo.fetch_by_date("NONEXISTENT", date(2000, 1, 1))
    assert result is None


@pytest.mark.asyncio
async def test_news_repo_fetch_by_date_returns_none_for_missing(news_repo):
    result = await news_repo.fetch_by_date("NONEXISTENT", date(2000, 1, 1))
    assert result is None


@pytest.mark.asyncio
async def test_sentiment_repo_fetch_by_date_returns_none_for_missing(sentiment_repo):
    result = await sentiment_repo.fetch_by_date("NONEXISTENT", date(2000, 1, 1))
    assert result is None


@pytest.mark.asyncio
async def test_price_repo_fetch_latest_returns_none_for_missing(price_repo):
    result = await price_repo.fetch_latest("NONEXISTENT")
    assert result is None


@pytest.mark.asyncio
async def test_price_repo_delete_by_date_raises_not_found(price_repo):
    with pytest.raises(NotFoundError):
        await price_repo.delete_by_date("NONEXISTENT", date(2000, 1, 1))


@pytest.mark.asyncio
async def test_news_repo_delete_by_date_raises_not_found(news_repo):
    with pytest.raises(NotFoundError):
        await news_repo.delete_by_date("NONEXISTENT", date(2000, 1, 1))


@pytest.mark.asyncio
async def test_sentiment_repo_delete_by_date_raises_not_found(sentiment_repo):
    with pytest.raises(NotFoundError):
        await sentiment_repo.delete_by_date("NONEXISTENT", date(2000, 1, 1))


@pytest.mark.asyncio
async def test_price_repo_fetch_all_returns_empty_for_missing(price_repo):
    result = await price_repo.fetch_all("NONEXISTENT")
    assert result == []


@pytest.mark.asyncio
async def test_news_repo_fetch_all_returns_empty_for_missing(news_repo):
    result = await news_repo.fetch_all("NONEXISTENT")
    assert result == []


@pytest.mark.asyncio
async def test_sentiment_repo_fetch_all_returns_empty_for_missing(sentiment_repo):
    result = await sentiment_repo.fetch_all("NONEXISTENT")
    assert result == []
