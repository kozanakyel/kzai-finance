from __future__ import annotations

import pytest

from ai.ml.feature_engineering import FeatureEngineer
from core.domain.entities import PriceDirection


@pytest.mark.asyncio
async def test_feature_engineering_builds_matrix_and_targets_from_real_data(real_market_snapshot):
    engineer = FeatureEngineer()
    prices = real_market_snapshot["prices"]
    sentiments = real_market_snapshot["sentiments"]

    features = engineer.build_feature_matrix(prices, sentiments)

    assert len(features) >= 2
    assert features[-1].next_day_direction is None
    assert all(
        item.next_day_direction in {PriceDirection.UP, PriceDirection.DOWN, PriceDirection.NEUTRAL, None}
        for item in features
    )

    X, y, dates = engineer.to_numpy(features)
    assert X.shape[0] == len(features) - 1
    assert X.shape[1] == len(engineer.get_feature_names())
    assert y.shape[0] == len(features) - 1
    assert len(dates) == len(features) - 1
    assert set(y.tolist()).issubset({0, 1, 2})
