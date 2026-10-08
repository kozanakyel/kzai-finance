"""Verify all domain and result models are proper Pydantic BaseModels."""

import pytest
from pydantic import BaseModel


def test_daily_price_is_pydantic():
    from core.domain.entities import DailyPrice

    assert issubclass(DailyPrice, BaseModel)


def test_daily_sentiment_is_pydantic():
    from core.domain.entities import DailySentiment

    assert issubclass(DailySentiment, BaseModel)


def test_news_item_is_pydantic():
    from core.domain.entities import NewsItem

    assert issubclass(NewsItem, BaseModel)


def test_prediction_result_is_pydantic():
    from core.domain.entities import PredictionResult

    assert issubclass(PredictionResult, BaseModel)


def test_sentiment_response_is_pydantic():
    from ai.schemas.crypto.sentiment_response import SentimentResponse

    assert issubclass(SentimentResponse, BaseModel)
    s = SentimentResponse(
        politics_score=0.5,
        fed_score=-0.3,
        trader_score=0.1,
        bitcoin_score=0.8,
        overall_score=0.4,
    )
    assert s.politics_score == 0.5
    assert s.explanation == ""


def test_vector_record_is_pydantic():
    from core.domain.vector_record import VectorRecord

    assert issubclass(VectorRecord, BaseModel)
