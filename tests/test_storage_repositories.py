from datetime import date

import pytest

from models.schemas import DailyPrice, DailySentiment
from storage.schema import init_db
from storage.uow import SqliteUnitOfWork


@pytest.mark.asyncio
async def test_repositories_round_trip(tmp_path):
    db_path = tmp_path / "store.db"
    await init_db(str(db_path))

    price = DailyPrice(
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
    sentiment = DailySentiment(
        date=date(2024, 1, 15),
        politics_sentiment=0.1,
        fed_sentiment=-0.2,
        trader_sentiment=0.3,
        bitcoin_sentiment=0.4,
        overall_sentiment=0.2,
        raw_news="Sample news",
        explanation="Sample explanation",
    )
    news_item = {"date": date(2024, 1, 15), "content": "Daily summary"}

    async with SqliteUnitOfWork(str(db_path)) as uow:
        await uow.prices.upsert_many("BTCUSDT", [price])
        await uow.news.upsert_many("BTCUSDT", [news_item])
        await uow.sentiments.upsert_many("BTCUSDT", [sentiment])

    async with SqliteUnitOfWork(str(db_path)) as uow:
        prices = await uow.prices.fetch_range("BTCUSDT", date(2024, 1, 15), date(2024, 1, 15))
        news = await uow.news.fetch_range("BTCUSDT", date(2024, 1, 15), date(2024, 1, 15))
        sentiments = await uow.sentiments.fetch_range("BTCUSDT", date(2024, 1, 15), date(2024, 1, 15))

    assert prices == [price]
    assert news == [news_item]
    assert sentiments == [sentiment]
