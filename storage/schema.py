"""
SQLite schema initialization.
"""
from __future__ import annotations

import os

import aiosqlite


SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS prices (
    symbol TEXT NOT NULL,
    date TEXT NOT NULL,
    open REAL NOT NULL,
    high REAL NOT NULL,
    low REAL NOT NULL,
    close REAL NOT NULL,
    volume REAL NOT NULL,
    buy_volume REAL NOT NULL,
    sell_volume REAL NOT NULL,
    price_change_pct REAL NOT NULL,
    volatility REAL NOT NULL,
    buy_sell_ratio REAL NOT NULL,
    PRIMARY KEY (symbol, date)
);

CREATE TABLE IF NOT EXISTS news (
    symbol TEXT NOT NULL,
    date TEXT NOT NULL,
    content TEXT NOT NULL,
    PRIMARY KEY (symbol, date)
);

CREATE TABLE IF NOT EXISTS sentiments (
    symbol TEXT NOT NULL,
    date TEXT NOT NULL,
    politics_sentiment REAL NOT NULL,
    fed_sentiment REAL NOT NULL,
    trader_sentiment REAL NOT NULL,
    bitcoin_sentiment REAL NOT NULL,
    overall_sentiment REAL NOT NULL,
    raw_news TEXT NOT NULL,
    explanation TEXT,
    PRIMARY KEY (symbol, date)
);

CREATE INDEX IF NOT EXISTS idx_prices_symbol_date ON prices(symbol, date);
CREATE INDEX IF NOT EXISTS idx_news_symbol_date ON news(symbol, date);
CREATE INDEX IF NOT EXISTS idx_sentiments_symbol_date ON sentiments(symbol, date);
"""


async def init_db(db_path: str) -> None:
    """Ensure the SQLite schema exists."""
    dir_path = os.path.dirname(db_path)
    if dir_path:
        os.makedirs(dir_path, exist_ok=True)

    async with aiosqlite.connect(db_path) as db:
        await db.execute("PRAGMA journal_mode=WAL;")
        await db.execute("PRAGMA foreign_keys = ON;")
        await db.executescript(SCHEMA_SQL)
        await db.commit()
