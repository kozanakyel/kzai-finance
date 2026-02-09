from datetime import date
from unittest.mock import AsyncMock, Mock

import pytest

from core.domain.entities import DailyPrice, DailySentiment, NewsItem
from infra.db.models import NewsORM, PriceORM, SentimentORM
from infra.db.repositories import NewsRepository, PriceRepository, SentimentRepository
from infra.db.uow import SqlAlchemyUnitOfWork


def _sample_price() -> DailyPrice:
    return DailyPrice(
        date=date(2024, 1, 15),
        open=100.0,
        high=110.0,
        low=95.0,
        close=105.0,
        volume=1000.0,
        buy_volume=600.0,
        sell_volume=400.0,
        price_change_pct=5.0,
        volatility=10.0,
        buy_sell_ratio=0.6,
    )


def _sample_sentiment() -> DailySentiment:
    return DailySentiment(
        date=date(2024, 1, 15),
        politics_sentiment=0.1,
        fed_sentiment=-0.2,
        trader_sentiment=0.3,
        bitcoin_sentiment=0.4,
        overall_sentiment=0.2,
        raw_news="Sample news",
        explanation="Sample explanation",
    )


@pytest.mark.asyncio
async def test_repositories_map_rows_and_execute_upserts():
    session = AsyncMock()

    price_row = PriceORM(
        symbol="BTCUSDT",
        date=date(2024, 1, 15),
        open=100.0,
        high=110.0,
        low=95.0,
        close=105.0,
        volume=1000.0,
        buy_volume=600.0,
        sell_volume=400.0,
        price_change_pct=5.0,
        volatility=10.0,
        buy_sell_ratio=0.6,
    )
    news_row = NewsORM(symbol="BTCUSDT", date=date(2024, 1, 15), content="Daily summary")
    sentiment_row = SentimentORM(
        symbol="BTCUSDT",
        date=date(2024, 1, 15),
        politics_sentiment=0.1,
        fed_sentiment=-0.2,
        trader_sentiment=0.3,
        bitcoin_sentiment=0.4,
        overall_sentiment=0.2,
        raw_news="Sample news",
        explanation="Sample explanation",
    )

    def _result_for(rows):
        result = Mock()
        result.scalars.return_value.all.return_value = rows
        return result

    session.execute.side_effect = [
        _result_for([price_row]),
        _result_for([news_row]),
        _result_for([sentiment_row]),
        None,
        None,
        None,
    ]

    price_repo = PriceRepository(session)
    news_repo = NewsRepository(session)
    sentiment_repo = SentimentRepository(session)

    prices = await price_repo.fetch_range("BTCUSDT", date(2024, 1, 15), date(2024, 1, 15))
    news = await news_repo.fetch_range("BTCUSDT", date(2024, 1, 15), date(2024, 1, 15))
    sentiments = await sentiment_repo.fetch_range("BTCUSDT", date(2024, 1, 15), date(2024, 1, 15))

    assert prices == [_sample_price()]
    assert news == [NewsItem(date=date(2024, 1, 15), content="Daily summary")]
    assert sentiments == [_sample_sentiment()]

    await price_repo.upsert_many("BTCUSDT", [_sample_price()])
    await news_repo.upsert_many("BTCUSDT", [NewsItem(date=date(2024, 1, 15), content="Daily summary")])
    await sentiment_repo.upsert_many("BTCUSDT", [_sample_sentiment()])
    assert session.execute.await_count == 6


@pytest.mark.asyncio
async def test_uow_commits_on_success_and_rolls_back_on_failure():
    session = AsyncMock()
    session_factory = Mock(return_value=session)

    async with SqlAlchemyUnitOfWork(session_factory=session_factory):
        pass

    session.commit.assert_awaited_once()
    session.close.assert_awaited_once()

    session_error = AsyncMock()
    session_factory_error = Mock(return_value=session_error)
    with pytest.raises(RuntimeError):
        async with SqlAlchemyUnitOfWork(session_factory=session_factory_error):
            raise RuntimeError("boom")

    session_error.rollback.assert_awaited_once()
    session_error.close.assert_awaited_once()
