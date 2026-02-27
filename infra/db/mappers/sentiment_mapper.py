"""Domain ↔ ORM mapping functions for DailySentiment / SentimentORM."""
from __future__ import annotations

from core.domain.entities import DailySentiment
from infra.db.models import SentimentORM


def orm_to_domain(row: SentimentORM) -> DailySentiment:
    return DailySentiment(
        date=row.date,
        politics_sentiment=row.politics_sentiment,
        fed_sentiment=row.fed_sentiment,
        trader_sentiment=row.trader_sentiment,
        bitcoin_sentiment=row.bitcoin_sentiment,
        overall_sentiment=row.overall_sentiment,
        raw_news=row.raw_news,
        explanation=row.explanation,
    )


def domain_to_orm_dict(symbol: str, sentiment: DailySentiment) -> dict:
    return {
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
