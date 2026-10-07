from __future__ import annotations

from datetime import date
from uuid import uuid4

import pytest
from sqlalchemy import delete

from core.domain.entities import DailyPrice, DailySentiment
from core.exceptions.errors import NotFoundError
from infra.db.models import PriceORM, SentimentORM
from infra.db.uow import SqlAlchemyUnitOfWork


# ---------------------------------------------------------------------------
# UoW round trips on synthetic rows (no network, no model; the `news` table
# these used to cover is gone — `daily_newspapers` has its own test file)
# ---------------------------------------------------------------------------


def _price(day: date, close: float) -> DailyPrice:
    return DailyPrice(date=day, open=close - 1, high=close + 2, low=close - 2, close=close,
                      volume=1234.5, price_change_pct=0.8, volatility=0.02)


def _sentiment(day: date, overall: float) -> DailySentiment:
    return DailySentiment(date=day, politics_sentiment=0.1, fed_sentiment=-0.2, trader_sentiment=0.3,
                          bitcoin_sentiment=0.4, overall_sentiment=overall, raw_news="paper", explanation="why")


async def _delete_symbol(*symbols: str) -> None:
    async with SqlAlchemyUnitOfWork() as uow:
        assert uow.session is not None
        for symbol in symbols:
            await uow.session.execute(delete(PriceORM).where(PriceORM.symbol == symbol))
            await uow.session.execute(delete(SentimentORM).where(SentimentORM.symbol == symbol))


@pytest.mark.asyncio
async def test_repositories_map_rows_and_execute_real_upserts():
    symbol = f"T{uuid4().hex[:10].upper()}USDT"
    day = date(2026, 9, 17)

    try:
        async with SqlAlchemyUnitOfWork() as uow:
            assert uow.prices is not None and uow.sentiments is not None
            await uow.prices.upsert_many(symbol, [_price(day, 100.0)])
            await uow.sentiments.upsert_many(symbol, [_sentiment(day, 0.5)])

        # The same day again: ON CONFLICT DO UPDATE, one row each, new values.
        async with SqlAlchemyUnitOfWork() as uow:
            assert uow.prices is not None and uow.sentiments is not None
            await uow.prices.upsert_many(symbol, [_price(day, 110.0)])
            await uow.sentiments.upsert_many(symbol, [_sentiment(day, -0.25)])

        async with SqlAlchemyUnitOfWork() as uow:
            assert uow.prices is not None and uow.sentiments is not None
            fetched_prices = await uow.prices.fetch_range(symbol, day, day)
            fetched_sentiments = await uow.sentiments.fetch_range(symbol, day, day)

        assert fetched_prices == [_price(day, 110.0)]
        assert fetched_sentiments == [_sentiment(day, -0.25)]
    finally:
        await _delete_symbol(symbol)


@pytest.mark.asyncio
async def test_uow_commits_on_success_and_rolls_back_on_failure():
    commit_symbol = f"T{uuid4().hex[:10].upper()}USDT"
    rollback_symbol = f"T{uuid4().hex[:10].upper()}USDT"
    day = date(2026, 9, 17)

    try:
        async with SqlAlchemyUnitOfWork() as uow:
            assert uow.prices is not None
            await uow.prices.upsert_many(commit_symbol, [_price(day, 100.0)])

        with pytest.raises(RuntimeError):
            async with SqlAlchemyUnitOfWork() as uow:
                assert uow.prices is not None
                await uow.prices.upsert_many(rollback_symbol, [_price(day, 100.0)])
                raise RuntimeError("forced rollback")

        async with SqlAlchemyUnitOfWork() as uow:
            assert uow.prices is not None
            committed = await uow.prices.fetch_range(commit_symbol, day, day)
            rolled_back = await uow.prices.fetch_range(rollback_symbol, day, day)

        assert committed == [_price(day, 100.0)]
        assert rolled_back == []
    finally:
        await _delete_symbol(commit_symbol, rollback_symbol)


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
async def test_sentiment_repo_delete_by_date_raises_not_found(sentiment_repo):
    with pytest.raises(NotFoundError):
        await sentiment_repo.delete_by_date("NONEXISTENT", date(2000, 1, 1))


@pytest.mark.asyncio
async def test_price_repo_fetch_all_returns_empty_for_missing(price_repo):
    result = await price_repo.fetch_all("NONEXISTENT")
    assert result == []


@pytest.mark.asyncio
async def test_sentiment_repo_fetch_all_returns_empty_for_missing(sentiment_repo):
    result = await sentiment_repo.fetch_all("NONEXISTENT")
    assert result == []
