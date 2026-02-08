"""
Repository classes for SQLite access.
"""
from __future__ import annotations

from datetime import date
from typing import Iterable

import aiosqlite

from models.schemas import DailyPrice, DailySentiment


class PriceRepository:
    def __init__(self, conn: aiosqlite.Connection):
        self._conn = conn

    async def fetch_range(self, symbol: str, start_date: date, end_date: date) -> list[DailyPrice]:
        cursor = await self._conn.execute(
            """
            SELECT date, open, high, low, close, volume, buy_volume, sell_volume,
                   price_change_pct, volatility, buy_sell_ratio
            FROM prices
            WHERE symbol = ? AND date BETWEEN ? AND ?
            ORDER BY date ASC
            """,
            (symbol, start_date.isoformat(), end_date.isoformat()),
        )
        rows = await cursor.fetchall()
        await cursor.close()

        return [
            DailyPrice(
                date=date.fromisoformat(row["date"]),
                open=row["open"],
                high=row["high"],
                low=row["low"],
                close=row["close"],
                volume=row["volume"],
                buy_volume=row["buy_volume"],
                sell_volume=row["sell_volume"],
                price_change_pct=row["price_change_pct"],
                volatility=row["volatility"],
                buy_sell_ratio=row["buy_sell_ratio"],
            )
            for row in rows
        ]

    async def upsert_many(self, symbol: str, prices: Iterable[DailyPrice]) -> None:
        data = [
            (
                symbol,
                p.date.isoformat(),
                p.open,
                p.high,
                p.low,
                p.close,
                p.volume,
                p.buy_volume,
                p.sell_volume,
                p.price_change_pct,
                p.volatility,
                p.buy_sell_ratio,
            )
            for p in prices
        ]
        if not data:
            return
        await self._conn.executemany(
            """
            INSERT INTO prices (
                symbol, date, open, high, low, close, volume, buy_volume, sell_volume,
                price_change_pct, volatility, buy_sell_ratio
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(symbol, date) DO UPDATE SET
                open=excluded.open,
                high=excluded.high,
                low=excluded.low,
                close=excluded.close,
                volume=excluded.volume,
                buy_volume=excluded.buy_volume,
                sell_volume=excluded.sell_volume,
                price_change_pct=excluded.price_change_pct,
                volatility=excluded.volatility,
                buy_sell_ratio=excluded.buy_sell_ratio
            """,
            data,
        )


class NewsRepository:
    def __init__(self, conn: aiosqlite.Connection):
        self._conn = conn

    async def fetch_range(self, symbol: str, start_date: date, end_date: date) -> list[dict]:
        cursor = await self._conn.execute(
            """
            SELECT date, content
            FROM news
            WHERE symbol = ? AND date BETWEEN ? AND ?
            ORDER BY date ASC
            """,
            (symbol, start_date.isoformat(), end_date.isoformat()),
        )
        rows = await cursor.fetchall()
        await cursor.close()
        return [
            {
                "date": date.fromisoformat(row["date"]),
                "content": row["content"],
            }
            for row in rows
        ]

    async def upsert_many(self, symbol: str, news_items: Iterable[dict]) -> None:
        data = [
            (symbol, item["date"].isoformat(), item["content"])
            for item in news_items
        ]
        if not data:
            return
        await self._conn.executemany(
            """
            INSERT INTO news (symbol, date, content)
            VALUES (?, ?, ?)
            ON CONFLICT(symbol, date) DO UPDATE SET
                content=excluded.content
            """,
            data,
        )


class SentimentRepository:
    def __init__(self, conn: aiosqlite.Connection):
        self._conn = conn

    async def fetch_range(self, symbol: str, start_date: date, end_date: date) -> list[DailySentiment]:
        cursor = await self._conn.execute(
            """
            SELECT date, politics_sentiment, fed_sentiment, trader_sentiment,
                   bitcoin_sentiment, overall_sentiment, raw_news, explanation
            FROM sentiments
            WHERE symbol = ? AND date BETWEEN ? AND ?
            ORDER BY date ASC
            """,
            (symbol, start_date.isoformat(), end_date.isoformat()),
        )
        rows = await cursor.fetchall()
        await cursor.close()
        return [
            DailySentiment(
                date=date.fromisoformat(row["date"]),
                politics_sentiment=row["politics_sentiment"],
                fed_sentiment=row["fed_sentiment"],
                trader_sentiment=row["trader_sentiment"],
                bitcoin_sentiment=row["bitcoin_sentiment"],
                overall_sentiment=row["overall_sentiment"],
                raw_news=row["raw_news"],
                explanation=row["explanation"] or "",
            )
            for row in rows
        ]

    async def upsert_many(self, symbol: str, sentiments: Iterable[DailySentiment]) -> None:
        data = [
            (
                symbol,
                s.date.isoformat(),
                s.politics_sentiment,
                s.fed_sentiment,
                s.trader_sentiment,
                s.bitcoin_sentiment,
                s.overall_sentiment,
                s.raw_news,
                s.explanation,
            )
            for s in sentiments
        ]
        if not data:
            return
        await self._conn.executemany(
            """
            INSERT INTO sentiments (
                symbol, date, politics_sentiment, fed_sentiment, trader_sentiment,
                bitcoin_sentiment, overall_sentiment, raw_news, explanation
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(symbol, date) DO UPDATE SET
                politics_sentiment=excluded.politics_sentiment,
                fed_sentiment=excluded.fed_sentiment,
                trader_sentiment=excluded.trader_sentiment,
                bitcoin_sentiment=excluded.bitcoin_sentiment,
                overall_sentiment=excluded.overall_sentiment,
                raw_news=excluded.raw_news,
                explanation=excluded.explanation
            """,
            data,
        )
