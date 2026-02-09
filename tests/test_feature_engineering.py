from datetime import date

from ai.ml.feature_engineering import FeatureEngineer
from core.domain.entities import DailyPrice, DailySentiment, PriceDirection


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


def test_feature_engineering_builds_matrix_and_targets():
    engineer = FeatureEngineer()
    prices = [
        _price(date(2024, 1, 1), 100.0),
        _price(date(2024, 1, 2), 102.0),  # UP
        _price(date(2024, 1, 3), 100.0),  # DOWN
        _price(date(2024, 1, 4), 100.5),  # NEUTRAL
    ]
    sentiments = [_sentiment(p.date) for p in prices]

    features = engineer.build_feature_matrix(prices, sentiments)

    assert len(features) == 4
    assert features[0].next_day_direction == PriceDirection.UP
    assert features[1].next_day_direction == PriceDirection.DOWN
    assert features[2].next_day_direction == PriceDirection.NEUTRAL
    assert features[3].next_day_direction is None

    X, y, dates = engineer.to_numpy(features)
    assert X.shape[0] == 3
    assert y.shape[0] == 3
    assert dates == [date(2024, 1, 1), date(2024, 1, 2), date(2024, 1, 3)]
