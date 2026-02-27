"""Standalone async chain for the full crypto analysis pipeline.

This chain composes agents + ML steps into a single callable for the
30-day BTCUSDT real-run scenario. DB writes happen only after all LLM
calls are complete (template rule: never hold DB session during LLM calls).
"""
from __future__ import annotations

from datetime import date

from ai.agents.news_agent import NewsAgent
from ai.agents.price_agent import PriceAgent
from ai.agents.sentiment_agent import SentimentAgent
from ai.ml.feature_engineering import FeatureEngineer
from ai.ml.trainer import ModelTrainer
from core.domain.entities import DailyPrice, DailySentiment, NewsItem, PredictionResult
from core.domain.repositories import IDataStore
from infra.libs.logger import get_logger

logger = get_logger("ai.chains.crypto_analysis")


async def run_crypto_analysis_chain(
    symbol: str,
    days: int,
    end_date: date,
    store: IDataStore,
) -> dict:
    """Run the full pipeline: prices → news → sentiment → features → prediction.

    Returns:
        dict with keys: prices, news, sentiments, features, prediction
    """
    logger.info({"message": "chain_start", "symbol": symbol, "days": days, "end_date": str(end_date)})

    # 1. Fetch prices (Binance, cached in DB)
    price_agent = PriceAgent(store=store)
    prices: list[DailyPrice] = await price_agent.fetch_and_process(
        days=days, symbol=symbol, end_date=end_date
    )
    logger.info({"message": "prices_fetched", "count": len(prices)})

    # 2. Fetch news (Perplexity, cached in DB)
    from utils.symbols import symbol_to_asset
    asset = symbol_to_asset(symbol)
    news_agent = NewsAgent(store=store)
    news_list: list[NewsItem] = await news_agent.fetch_news_range(
        end_date=end_date, days=days, asset=asset, symbol=symbol
    )
    logger.info({"message": "news_fetched", "count": len(news_list)})

    # 3. Analyze sentiments (OpenAI, cached in DB)
    sentiment_agent = SentimentAgent(store=store)
    sentiments: list[DailySentiment] = await sentiment_agent.analyze_all(
        news_list, symbol=symbol
    )
    logger.info({"message": "sentiments_analyzed", "count": len(sentiments)})

    # 4. Build feature matrix + train model (in-memory, no DB)
    engineer = FeatureEngineer()
    features = engineer.build_feature_matrix(prices, sentiments)
    X, y, dates = engineer.to_numpy(features)

    trainer = ModelTrainer()
    latest_features = features[-1]
    prediction: PredictionResult = trainer.train_and_predict(X, y, latest_features)
    logger.info({
        "message": "prediction_done",
        "direction": prediction.predicted_direction.value,
        "confidence": round(prediction.confidence, 4),
    })

    return {
        "prices": prices,
        "news": news_list,
        "sentiments": sentiments,
        "features": features,
        "prediction": prediction,
    }
