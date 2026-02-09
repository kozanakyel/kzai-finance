"""
Bitcoin Price Prediction System - Phase 1
Runs entire pipeline in memory, outputs prediction.

Usage:
    python main.py
"""
import asyncio
from datetime import date
import argparse

from ai.agents.price_agent import PriceAgent
from ai.agents.news_agent import NewsAgent
from ai.agents.sentiment_agent import SentimentAgent
from ai.ml.feature_engineering import FeatureEngineer
from ai.ml.trainer import ModelTrainer
from core.config.settings import settings
from infra.db.store import DataStore
from utils.symbols import normalize_symbol, symbol_to_asset


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run the crypto prediction pipeline.")
    parser.add_argument("--symbol", default=settings.default_symbol,
                        help="Trading pair symbol (e.g., BTCUSDT, ETHUSDT, BTC).")
    parser.add_argument("--days", type=int, default=settings.fetch_days,
                        help="Number of days to fetch for prices/news.")
    parser.add_argument("--end-date", default=None,
                        help="End date in YYYY-MM-DD format (defaults to today).")
    return parser.parse_args()


async def main():
    args = parse_args()
    normalized_symbol = normalize_symbol(args.symbol)
    asset = symbol_to_asset(normalized_symbol)
    end_date = date.fromisoformat(args.end_date) if args.end_date else date.today()
    store = DataStore()
    await store.initialize()

    print("=" * 60)
    print("CRYPTO PRICE PREDICTION SYSTEM - PHASE 1")
    print("=" * 60)
    print(f"Symbol: {normalized_symbol} | Days: {args.days} | End date: {end_date}")

    # Step 1: Fetch prices from Binance
    print("\n[1/5] Fetching prices from Binance...")
    price_agent = PriceAgent(store=store)
    prices = await price_agent.fetch_and_process(
        days=args.days,
        symbol=normalized_symbol,
        end_date=end_date,
    )
    print(f"  Got {len(prices)} days of price data:")
    for p in prices:
        print(f"    {p.date}: ${p.close:,.2f} ({p.price_change_pct:+.2f}%)")

    # Step 2: Fetch news from Perplexity
    print("\n[2/5] Fetching news from Perplexity...")
    news_agent = NewsAgent(store=store)
    news_list = await news_agent.fetch_news_range(
        end_date=end_date,
        days=args.days,
        asset=asset,
        symbol=normalized_symbol,
    )
    print(f"  Got news for {len(news_list)} days")

    # Step 3: Analyze sentiment with OpenAI
    print("\n[3/5] Analyzing sentiment with OpenAI...")
    sentiment_agent = SentimentAgent(store=store)
    sentiments = await sentiment_agent.analyze_all(news_list, symbol=normalized_symbol)
    print("  Sentiment scores:")
    for s in sentiments:
        print(f"    {s.date}: overall={s.overall_sentiment:+.2f}, "
              f"fed={s.fed_sentiment:+.2f}, btc={s.bitcoin_sentiment:+.2f}")

    # Step 4: Build feature matrix
    print("\n[4/5] Building feature matrix...")
    engineer = FeatureEngineer()
    features = engineer.build_feature_matrix(prices, sentiments)
    X, y, dates = engineer.to_numpy(features)
    print(f"  Feature matrix: {X.shape[0]} samples x {X.shape[1]} features")

    # Step 5: Train model and predict
    print("\n[5/5] Training model and predicting...")
    trainer = ModelTrainer()
    latest_features = features[-1]  # Most recent day
    result = trainer.train_and_predict(X, y, latest_features)

    # Output results
    print("\n" + "=" * 60)
    print("PREDICTION RESULT")
    print("=" * 60)
    print(f"Date: {result.prediction_date}")
    print(f"Prediction: Bitcoin will go {result.predicted_direction.value} tomorrow")
    print(f"Confidence: {result.confidence:.1%}")
    print(f"Explanation: {result.explanation}")

    print("\nTop Feature Importance:")
    for name, imp in sorted(result.feature_importance.items(),
                           key=lambda x: x[1], reverse=True)[:5]:
        print(f"  {name}: {imp:.3f}")

    print("\n" + "=" * 60)
    print("SENTIMENT MATRIX")
    print("=" * 60)
    print(f"{'Date':<12} {'Close':>10} {'Vol(M)':>10} {'B/S':>6} "
          f"{'Pol':>6} {'Fed':>6} {'Trd':>6} {'BTC':>6} {'Dir':<8}")
    print("-" * 80)
    for f in features:
        direction = f.next_day_direction.value if f.next_day_direction else "PREDICT"
        print(f"{str(f.date):<12} {f.close:>10,.0f} {f.volume/1e6:>10,.1f} "
              f"{f.buy_sell_ratio:>6.2f} {f.politics_sentiment:>+6.2f} "
              f"{f.fed_sentiment:>+6.2f} {f.trader_sentiment:>+6.2f} "
              f"{f.bitcoin_sentiment:>+6.2f} {direction:<8}")

    print("=" * 60)


if __name__ == "__main__":
    asyncio.run(main())
