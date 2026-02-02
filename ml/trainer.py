"""
ML Model Trainer.
Trains XGBoost classifier for price direction prediction.
"""
import numpy as np
from xgboost import XGBClassifier
from sklearn.metrics import accuracy_score
from models.schemas import PredictionResult, PriceDirection, DailyFeatures
from ml.feature_engineering import FeatureEngineer


class ModelTrainer:
    """Trains and evaluates XGBoost model."""

    FEATURE_NAMES = FeatureEngineer.get_feature_names()

    def __init__(self):
        self.model = XGBClassifier(
            n_estimators=50,
            max_depth=3,
            learning_rate=0.1,
            objective="multi:softmax",
            num_class=3,
            random_state=42,
            eval_metric="mlogloss"
        )

    def train_and_predict(
        self,
        X: np.ndarray,
        y: np.ndarray,
        latest_features: DailyFeatures
    ) -> PredictionResult:
        """
        Train on historical data and predict for latest day.

        Args:
            X: Training features
            y: Training targets
            latest_features: Features for prediction day

        Returns:
            PredictionResult object
        """
        # Train model
        self.model.fit(X, y)

        # Validate on training data
        y_pred = self.model.predict(X)
        accuracy = accuracy_score(y, y_pred)
        print(f"  Training accuracy: {accuracy:.2%}")

        # Predict for tomorrow
        X_latest = np.array([[
            latest_features.close,
            latest_features.volume,
            latest_features.price_change_pct,
            latest_features.volatility,
            latest_features.buy_sell_ratio,
            latest_features.politics_sentiment,
            latest_features.fed_sentiment,
            latest_features.trader_sentiment,
            latest_features.bitcoin_sentiment,
            latest_features.overall_sentiment
        ]])

        pred_class = self.model.predict(X_latest)[0]
        pred_proba = self.model.predict_proba(X_latest)[0]

        direction_map = {
            0: PriceDirection.DOWN,
            1: PriceDirection.NEUTRAL,
            2: PriceDirection.UP
        }
        direction = direction_map[pred_class]
        confidence = float(pred_proba[pred_class])

        # Feature importance
        importance = dict(zip(self.FEATURE_NAMES, self.model.feature_importances_))
        top_features = sorted(importance.items(), key=lambda x: x[1], reverse=True)[:3]

        return PredictionResult(
            prediction_date=latest_features.date,
            predicted_direction=direction,
            confidence=confidence,
            feature_importance=importance,
            explanation=f"Key factors: {', '.join([f[0] for f in top_features])}"
        )
