"""
Bitcoin Price Prediction -- 30-Day BTCUSDT Real Run
Phase 1+2 Architecture: chain -> agents -> LLM services -> Supabase

Usage:
    python main.py
"""
import asyncio
import time
from datetime import date

from ai.chains.crypto_analysis_chain import run_crypto_analysis_chain
from infra.db.store import DataStore

SYMBOL = "BTCUSDT"
DAYS   = 30


def _sep(char="=", width=68):
    print(char * width)


async def main() -> None:
    start_ts = time.time()
    end_date = date.today()

    _sep()
    print("  BTCUSDT 30-DAY PREDICTION  |  Phase 1+2  |  Real Data")
    _sep()
    print(f"  Symbol : {SYMBOL}")
    print(f"  Days   : {DAYS}")
    print(f"  To     : {end_date}")
    _sep("-")
    print("  Initialising database...")

    store = DataStore()
    await store.initialize()

    print("  Running analysis chain (prices -> news -> sentiment -> ML)...")
    result = await run_crypto_analysis_chain(
        symbol=SYMBOL,
        days=DAYS,
        end_date=end_date,
        store=store,
    )

    prices     = result["prices"]
    sentiments = result["sentiments"]
    features   = result["features"]
    prediction = result["prediction"]

    # ── 1. Price table ──────────────────────────────────────────────────────
    print(f"\n{'Date':<12} {'Close':>12} {'Chg%':>7} {'Vol M':>10} {'B/S':>6} {'High':>12} {'Low':>12}")
    _sep("-")
    for p in prices:
        sign = "+" if p.price_change_pct >= 0 else ""
        print(f"{str(p.date):<12} {p.close:>12,.2f} {sign}{p.price_change_pct:>6.2f}% "
              f"{p.volume/1e6:>10,.1f} {p.buy_sell_ratio:>6.3f} "
              f"{p.high:>12,.2f} {p.low:>12,.2f}")

    # ── 2. Sentiment matrix ─────────────────────────────────────────────────
    print(f"\n{'Date':<12} {'Pol':>6} {'Fed':>6} {'Trd':>6} {'BTC':>6} {'All':>6} {'Dir':<8}")
    _sep("-")
    for f in features:
        direction = f.next_day_direction.value if f.next_day_direction else "PREDICT"
        print(f"{str(f.date):<12} {f.politics_sentiment:>+6.2f} {f.fed_sentiment:>+6.2f} "
              f"{f.trader_sentiment:>+6.2f} {f.bitcoin_sentiment:>+6.2f} "
              f"{f.overall_sentiment:>+6.2f} {direction:<8}")

    # ── 3. Prediction ───────────────────────────────────────────────────────
    _sep()
    print("  PREDICTION RESULT")
    _sep()
    print(f"  Date       : {prediction.prediction_date}")
    print(f"  Direction  : {prediction.predicted_direction.value}")
    print(f"  Confidence : {prediction.confidence:.1%}")
    print(f"  Explanation: {prediction.explanation}")

    # ── 4. Feature importances with ASCII bar ───────────────────────────────
    print("\n  Top 10 Feature Importances:")
    top10 = sorted(prediction.feature_importance.items(), key=lambda x: x[1], reverse=True)[:10]
    for i, (name, imp) in enumerate(top10, 1):
        bar = "#" * int(imp * 40)
        print(f"  {i:2}. {name:<30} {imp:.4f}  {bar}")

    # ── 5. Summary footer ───────────────────────────────────────────────────
    elapsed = time.time() - start_ts
    _sep()
    print(f"  Done in {elapsed:.1f}s  |  {len(prices)} price days  |  {len(sentiments)} sentiment days")
    _sep()


if __name__ == "__main__":
    asyncio.run(main())
