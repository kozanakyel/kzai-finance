"""
Bitcoin Price Prediction System - Phase 1
Runs entire pipeline in memory, outputs prediction.

Usage:
    python main.py
"""
from datetime import date

from agents.price_agent import PriceAgent
from agents.news_agent import NewsAgent
from agents.sentiment_agent import SentimentAgent
from ml.feature_engineering import FeatureEngineer
from ml.trainer import ModelTrainer


def main():
    print("=" * 60)
    print("BITCOIN PRICE PREDICTION SYSTEM - PHASE 1")
    print("=" * 60)

    # Step 1: Fetch prices from Binance
    print("\n[1/5] Fetching Bitcoin prices from Binance...")
    price_agent = PriceAgent()
    prices = price_agent.fetch_and_process(days=7)
    print(f"  Got {len(prices)} days of price data:")
    for p in prices:
        print(f"    {p.date}: ${p.close:,.2f} ({p.price_change_pct:+.2f}%)")

    # Step 2: Fetch news from Perplexity
    print("\n[2/5] Fetching news from Perplexity...")
    news_agent = NewsAgent()
    news_list = news_agent.fetch_weekly_news(end_date=date.today(), days=7)
    print(f"  Got news for {len(news_list)} days")

    # Step 3: Analyze sentiment with OpenAI
    print("\n[3/5] Analyzing sentiment with OpenAI...")
    sentiment_agent = SentimentAgent()
    sentiments = sentiment_agent.analyze_all(news_list)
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
    main()
