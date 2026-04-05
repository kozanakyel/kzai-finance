"""Class-based async chain for the full crypto analysis pipeline.

This chain composes agents + ML steps into a single callable for the
30-day BTCUSDT real-run scenario. DB writes happen only after all LLM
calls are complete (template rule: never hold DB session during LLM calls).
"""

from __future__ import annotations

from datetime import date

from langsmith import traceable

from ai.agents.news_agent import NewsAgent
from ai.agents.price_agent import PriceAgent
from ai.agents.sentiment_agent import SentimentAgent
from ai.ml.feature_engineering import FeatureEngineer
from ai.ml.trainer import ModelTrainer
from core.domain.entities import (
    DailyFeatures,
    DailyPrice,
    DailySentiment,
    NewsItem,
    PredictionResult,
    PriceDirection,
)
from core.domain.repositories import IDataStore
from infra.libs.logger import get_logger
from utils.symbols import symbol_to_asset

logger = get_logger("ai.chains.crypto_analysis")


class CryptoAnalysisChain:
    """OOP pipeline: prices → news → sentiment → features → prediction.

    Each pipeline step is an independent method, making the chain easy
    to test and extend without touching the overall orchestration.
    """

    def __init__(
        self,
        symbol: str,
        days: int,
        end_date: date,
        store: IDataStore,
    ) -> None:
        self.symbol = symbol
        self.days = days
        self.end_date = end_date
        self.store = store

        self.warnings: list[str] = []
        self.prices: list[DailyPrice] = []
        self.news: list[NewsItem] = []
        self.sentiments: list[DailySentiment] = []
        self.features: list[DailyFeatures] = []
        self.prediction: PredictionResult | None = None

    # ------------------------------------------------------------------
    # Individual pipeline steps
    # ------------------------------------------------------------------

    async def fetch_prices(self) -> list[DailyPrice]:
        """Step 1: Fetch prices from Binance (cached in DB)."""
        price_agent = PriceAgent(store=self.store)
        self.prices = await price_agent.fetch_and_process(
            days=self.days,
            symbol=self.symbol,
            end_date=self.end_date,
        )
        logger.info({"message": "prices_fetched", "count": len(self.prices)})
        return self.prices

    async def fetch_news(self) -> list[NewsItem]:
        """Step 2: Fetch news from Perplexity (cached in DB)."""
        asset = symbol_to_asset(self.symbol)
        news_agent = NewsAgent(store=self.store)
        self.news = await news_agent.fetch_news_range(
            end_date=self.end_date,
            days=self.days,
            asset=asset,
            symbol=self.symbol,
        )
        logger.info({"message": "news_fetched", "count": len(self.news)})
        return self.news

    async def analyze_sentiments(self) -> list[DailySentiment]:
        """Step 3: Analyze sentiments via OpenAI (cached in DB)."""
        sentiment_agent = SentimentAgent(store=self.store)
        self.sentiments = await sentiment_agent.analyze_all(
            self.news,
            symbol=self.symbol,
        )
        logger.info({"message": "sentiments_analyzed", "count": len(self.sentiments)})
        return self.sentiments

    def build_features(self) -> list[DailyFeatures]:
        """Step 4: Build feature matrix from prices + sentiments (in-memory)."""
        engineer = FeatureEngineer()
        self.features = engineer.build_feature_matrix(self.prices, self.sentiments)
        logger.info({"message": "features_built", "count": len(self.features)})
        return self.features

    def predict(self) -> PredictionResult:
        """Step 5: Train XGBoost model and produce a prediction."""
        engineer = FeatureEngineer()
        trainer = ModelTrainer()
        latest_features = self.features[-1] if self.features else None

        try:
            if latest_features is None:
                raise ValueError("insufficient overlapping price and sentiment history")
            X, y, _ = engineer.to_numpy(self.features)
            if X.size == 0:
                raise ValueError(
                    "not enough labeled rows to train the prediction model"
                )
            if len(set(y.tolist())) < 2:
                raise ValueError("insufficient class diversity for reliable training")
            self.prediction = trainer.train_and_predict(X, y, latest_features)
            logger.info(
                {
                    "message": "prediction_done",
                    "direction": self.prediction.predicted_direction.value,
                    "confidence": round(self.prediction.confidence, 4),
                }
            )
        except Exception as exc:
            warning = f"Prediction unavailable or low-confidence: {exc}"
            self.warnings.append(warning)
            logger.warning(
                {
                    "message": "prediction_fallback",
                    "symbol": self.symbol,
                    "error": str(exc),
                }
            )
            self.prediction = PredictionResult(
                prediction_date=(
                    latest_features.date if latest_features else self.end_date
                ),
                predicted_direction=PriceDirection.NEUTRAL,
                confidence=0.0,
                feature_importance={name: 0.0 for name in trainer.FEATURE_NAMES},
                explanation=warning,
            )

        return self.prediction

    # ------------------------------------------------------------------
    # Full orchestration
    # ------------------------------------------------------------------

    @traceable(
        run_type="chain",
        name="crypto_analysis_chain",
        tags=["crypto_analysis_chain_runner"],
        metadata={"version": "1.0"},
    )
    async def run(self) -> dict:
        """Execute the full pipeline and return the aggregated result dict."""
        logger.info(
            {
                "message": "chain_start",
                "symbol": self.symbol,
                "days": self.days,
                "end_date": str(self.end_date),
            }
        )

        await self.fetch_prices()
        await self.fetch_news()
        await self.analyze_sentiments()
        self.build_features()
        self.predict()

        return {
            "prices": self.prices,
            "news": self.news,
            "sentiments": self.sentiments,
            "features": self.features,
            "prediction": self.prediction,
            "warnings": self.warnings,
        }


# ------------------------------------------------------------------
# Backward-compatible free function
# ------------------------------------------------------------------


async def run_crypto_analysis_chain(
    symbol: str,
    days: int,
    end_date: date,
    store: IDataStore,
) -> dict:
    """Thin wrapper kept for backward compatibility with existing callers."""
    chain = CryptoAnalysisChain(
        symbol=symbol, days=days, end_date=end_date, store=store
    )
    return await chain.run()
