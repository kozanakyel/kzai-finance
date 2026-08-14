"""Feature engineering for ML pipeline."""
from __future__ import annotations

import numpy as np

from core.domain.entities import DailyFeatures, DailyPrice, DailySentiment, PriceDirection


class FeatureEngineer:
    DIRECTION_THRESHOLD = 1.0

    def build_feature_matrix(
        self,
        prices: list[DailyPrice],
        sentiments: list[DailySentiment],
    ) -> list[DailyFeatures]:
        price_by_date = {item.date: item for item in prices}
        sentiment_by_date = {item.date: item for item in sentiments}
        dates = sorted(set(price_by_date.keys()) & set(sentiment_by_date.keys()))

        features: list[DailyFeatures] = []
        for index, dt in enumerate(dates):
            price = price_by_date[dt]
            sentiment = sentiment_by_date[dt]
            direction = None
            if index < len(dates) - 1:
                next_price = price_by_date.get(dates[index + 1])
                if next_price:
                    pct = ((next_price.close - price.close) / price.close) * 100
                    if pct > self.DIRECTION_THRESHOLD:
                        direction = PriceDirection.UP
                    elif pct < -self.DIRECTION_THRESHOLD:
                        direction = PriceDirection.DOWN
                    else:
                        direction = PriceDirection.NEUTRAL

            features.append(
                DailyFeatures(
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
                    next_day_direction=direction,
                )
            )

        return features

    def to_numpy(self, features: list[DailyFeatures]) -> tuple[np.ndarray, np.ndarray, list]:
        valid_features = [item for item in features if item.next_day_direction is not None]
        X = np.array(
            [
                [
                    item.close,
                    item.volume,
                    item.price_change_pct,
                    item.volatility,
                    item.politics_sentiment,
                    item.fed_sentiment,
                    item.trader_sentiment,
                    item.bitcoin_sentiment,
                    item.overall_sentiment,
                ]
                for item in valid_features
            ]
        )

        direction_map = {
            PriceDirection.DOWN: 0,
            PriceDirection.NEUTRAL: 1,
            PriceDirection.UP: 2,
        }
        y = np.array([direction_map[item.next_day_direction] for item in valid_features])
        return X, y, [item.date for item in valid_features]

    @staticmethod
    def get_feature_names() -> list[str]:
        """The model's input columns, in fixed index-sensitive order.

        ``buy_sell_ratio`` is deliberately absent. Only Binance exposes the taker
        buy/sell split; yfinance and CCXT return nothing, and ``PriceAgent`` then
        writes a neutral ``1.0`` where Binance writes a measured ~0.5. Feeding
        that column to XGBoost trains it on the provider identity rather than on
        market behaviour, so with yfinance leading the chain the column is kept as
        stored data (reports still show it) but is no longer a model input.
        """
        return [
            "close",
            "volume",
            "price_change_pct",
            "volatility",
            "politics_sentiment",
            "fed_sentiment",
            "trader_sentiment",
            "bitcoin_sentiment",
            "overall_sentiment",
        ]

