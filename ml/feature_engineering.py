"""
Feature Engineering for ML Pipeline.
Combines price and sentiment data into feature matrix.
"""
import numpy as np
from models.schemas import DailyPrice, DailySentiment, DailyFeatures, PriceDirection


class FeatureEngineer:
    """Transforms raw data into ML-ready features."""

    DIRECTION_THRESHOLD = 1.0  # 1% = UP, -1% = DOWN

    def build_feature_matrix(
        self,
        prices: list[DailyPrice],
        sentiments: list[DailySentiment]
    ) -> list[DailyFeatures]:
        """
        Merge price and sentiment data into feature matrix.

        Args:
            prices: List of DailyPrice objects
            sentiments: List of DailySentiment objects

        Returns:
            List of DailyFeatures objects
        """
        # Create lookups by date
        price_by_date = {p.date: p for p in prices}
        sentiment_by_date = {s.date: s for s in sentiments}

        # Get common dates sorted
        dates = sorted(set(price_by_date.keys()) & set(sentiment_by_date.keys()))

        features = []
        for i, dt in enumerate(dates):
            price = price_by_date[dt]
            sentiment = sentiment_by_date[dt]

            # Calculate next day direction (target variable)
            direction = None
            if i < len(dates) - 1:
                next_price = price_by_date.get(dates[i + 1])
                if next_price:
                    pct = ((next_price.close - price.close) / price.close) * 100
                    if pct > self.DIRECTION_THRESHOLD:
                        direction = PriceDirection.UP
                    elif pct < -self.DIRECTION_THRESHOLD:
                        direction = PriceDirection.DOWN
                    else:
                        direction = PriceDirection.NEUTRAL

            features.append(DailyFeatures(
                date=dt,
                close=price.close,
                volume=price.volume,
                price_change_pct=price.price_change_pct,
                volatility=price.volatility,
                buy_sell_ratio=price.buy_sell_ratio,
                politics_sentiment=sentiment.politics_sentiment,
                fed_sentiment=sentiment.fed_sentiment,
                trader_sentiment=sentiment.trader_sentiment,
                bitcoin_sentiment=sentiment.bitcoin_sentiment,
                overall_sentiment=sentiment.overall_sentiment,
                next_day_direction=direction
            ))

        return features

    def to_numpy(self, features: list[DailyFeatures]) -> tuple[np.ndarray, np.ndarray, list]:
        """
        Convert features to numpy arrays for ML training.

        Args:
            features: List of DailyFeatures objects

        Returns:
            X: Feature matrix (n_samples, n_features)
            y: Target vector (n_samples,)
            dates: List of dates
        """
        # Filter out samples without target (last day)
        valid = [f for f in features if f.next_day_direction is not None]

        X = np.array([[
            f.close,
            f.volume,
            f.price_change_pct,
            f.volatility,
            f.buy_sell_ratio,
            f.politics_sentiment,
            f.fed_sentiment,
            f.trader_sentiment,
            f.bitcoin_sentiment,
            f.overall_sentiment
        ] for f in valid])

        direction_map = {
            PriceDirection.DOWN: 0,
            PriceDirection.NEUTRAL: 1,
            PriceDirection.UP: 2
        }
        y = np.array([direction_map[f.next_day_direction] for f in valid])

        return X, y, [f.date for f in valid]

    @staticmethod
    def get_feature_names() -> list[str]:
        """Get list of feature names in order."""
        return [
            "close",
            "volume",
            "price_change_pct",
            "volatility",
            "buy_sell_ratio",
            "politics_sentiment",
            "fed_sentiment",
            "trader_sentiment",
            "bitcoin_sentiment",
            "overall_sentiment"
        ]
