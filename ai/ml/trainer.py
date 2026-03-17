"""XGBoost model training and prediction."""

from __future__ import annotations

import numpy as np
from sklearn.metrics import accuracy_score
from xgboost import XGBClassifier

from ai.ml.feature_engineering import FeatureEngineer
from core.domain.entities import DailyFeatures, PredictionResult, PriceDirection


class ModelTrainer:
    FEATURE_NAMES = FeatureEngineer.get_feature_names()

    def __init__(self):
        self.model = XGBClassifier(
            n_estimators=50,
            max_depth=3,
            learning_rate=0.1,
            objective="multi:softmax",
            num_class=3,
            random_state=42,
            eval_metric="mlogloss",
        )

    # Canonical label mapping: PriceDirection enum ordinal → int
    _DIRECTION_TO_INT = {
        PriceDirection.DOWN: 0,
        PriceDirection.NEUTRAL: 1,
        PriceDirection.UP: 2,
    }
    _INT_TO_DIRECTION = {v: k for k, v in _DIRECTION_TO_INT.items()}

    def train_and_predict(
        self,
        X: np.ndarray,
        y: np.ndarray,
        latest_features: DailyFeatures,
    ) -> PredictionResult:
        # XGBoost requires 0-based contiguous labels.
        # With small samples not all 3 classes may be present.
        unique_classes = np.unique(y)
        if len(unique_classes) < 2:
            raise ValueError("Need at least 2 distinct classes to train.")

        label_map = {old: new for new, old in enumerate(unique_classes)}
        reverse_map = {new: old for old, new in label_map.items()}
        y_remapped = np.array([label_map[v] for v in y])

        self.model.set_params(num_class=len(unique_classes))
        self.model.fit(X, y_remapped)
        y_pred = self.model.predict(X)
        accuracy = accuracy_score(y_remapped, y_pred)
        print(f"  Training accuracy: {accuracy:.2%}")

        X_latest = np.array(
            [
                [
                    latest_features.close,
                    latest_features.volume,
                    latest_features.price_change_pct,
                    latest_features.volatility,
                    latest_features.buy_sell_ratio,
                    latest_features.politics_sentiment,
                    latest_features.fed_sentiment,
                    latest_features.trader_sentiment,
                    latest_features.bitcoin_sentiment,
                    latest_features.overall_sentiment,
                ]
            ]
        )
        pred_remapped = int(self.model.predict(X_latest)[0])
        pred_proba = self.model.predict_proba(X_latest)[0]

        pred_original = reverse_map[pred_remapped]
        direction = self._INT_TO_DIRECTION[pred_original]
        confidence = float(pred_proba[pred_remapped])

        importance = dict(zip(self.FEATURE_NAMES, self.model.feature_importances_))
        top_features = sorted(
            importance.items(), key=lambda item: item[1], reverse=True
        )[:3]
        return PredictionResult(
            prediction_date=latest_features.date,
            predicted_direction=direction,
            confidence=confidence,
            feature_importance=importance,
            explanation=f"Key factors: {', '.join([name for name, _ in top_features])}",
        )
