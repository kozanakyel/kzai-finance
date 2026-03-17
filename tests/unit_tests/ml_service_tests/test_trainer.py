from __future__ import annotations

import pytest

from ai.ml.feature_engineering import FeatureEngineer
from ai.ml.trainer import ModelTrainer


@pytest.mark.asyncio
async def test_model_trainer_returns_prediction_from_real_data(real_market_snapshot):
    engineer = FeatureEngineer()
    features = engineer.build_feature_matrix(
        real_market_snapshot["prices"],
        real_market_snapshot["sentiments"],
    )
    X, y, _ = engineer.to_numpy(features)

    if len(set(y.tolist())) < 2:
        pytest.skip("Real-data sample did not contain enough class diversity for stable model training.")

    trainer = ModelTrainer()
    result = trainer.train_and_predict(X, y, features[-1])

    assert result.prediction_date == features[-1].date
    assert 0.0 <= result.confidence <= 1.0
    assert result.feature_importance
    assert result.explanation
