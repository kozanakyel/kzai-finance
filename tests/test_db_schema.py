import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pytest

from storage.schema import init_db
from storage.uow import SqliteUnitOfWork


@pytest.mark.asyncio
async def test_db_schema_creates_tables(tmp_path):
    db_path = tmp_path / "schema.db"
    await init_db(str(db_path))

    async with SqliteUnitOfWork(str(db_path)) as uow:
        cursor = await uow._conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"
        )
        rows = await cursor.fetchall()
        await cursor.close()
        
    async with SqliteUnitOfWork(str(db_path)) as uow:
        # read and print all the price news and sentiment records to verify they are empty
        price_cursor = await uow._conn.execute("SELECT * FROM prices")
        price_rows = await price_cursor.fetchall()
        await price_cursor.close()
        print(f"Prices table rows: {price_rows}")
        news_cursor = await uow._conn.execute("SELECT * FROM news")
        news_rows = await news_cursor.fetchall()
        await news_cursor.close()
        print(f"News table rows: {news_rows}")
        sentiment_cursor = await uow._conn.execute("SELECT * FROM sentiments")
        sentiment_rows = await sentiment_cursor.fetchall()
        await sentiment_cursor.close()
        print(f"Sentiments table rows: {sentiment_rows}")
        

    names = [row["name"] for row in rows]
    assert "prices" in names
    assert "news" in names
    assert "sentiments" in names

    print(f"Tables in DB: {names}")
    for row in rows:
        print(f"  - {dict(row)}")
