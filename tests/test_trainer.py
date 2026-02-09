from datetime import date

from ai.ml.feature_engineering import FeatureEngineer
from ai.ml.trainer import ModelTrainer
from core.domain.entities import DailyPrice, DailySentiment


def _price(day: date, close: float) -> DailyPrice:
    return DailyPrice(
        date=day,
        open=close,
        high=close,
        low=close,
        close=close,
        volume=1000.0,
        buy_volume=600.0,
        sell_volume=400.0,
        price_change_pct=0.0,
        volatility=0.0,
        buy_sell_ratio=0.6,
    )


def _sentiment(day: date) -> DailySentiment:
    return DailySentiment(
        date=day,
        politics_sentiment=0.1,
        fed_sentiment=0.0,
        trader_sentiment=0.2,
        bitcoin_sentiment=0.3,
        overall_sentiment=0.15,
        raw_news="Sample news",
    )


def test_model_trainer_returns_prediction():
    prices = [
        _price(date(2024, 1, 1), 100.0),
        _price(date(2024, 1, 2), 102.0),
        _price(date(2024, 1, 3), 100.0),
        _price(date(2024, 1, 4), 100.5),
    ]
    sentiments = [_sentiment(p.date) for p in prices]

    engineer = FeatureEngineer()
    features = engineer.build_feature_matrix(prices, sentiments)
    X, y, _ = engineer.to_numpy(features)

    trainer = ModelTrainer()
    result = trainer.train_and_predict(X, y, features[-1])

    assert result.prediction_date == date(2024, 1, 4)
    assert 0.0 <= result.confidence <= 1.0
    assert result.feature_importance
    assert result.explanation
