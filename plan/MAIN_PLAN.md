# Bitcoin Price Prediction System - Phase 1 Plan
## AI-Powered Financial Analysis with News Sentiment

---

## 1. PHASE 1 OBJECTIVE (MVP)

**Goal:** Get the system working end-to-end in memory, verify results, NO file persistence.

### Pipeline Steps:
1. Fetch BTC prices from Binance (7 days hourly) → In memory
2. Fetch news from Perplexity (7 days, US politics/Fed/traders) → In memory
3. Analyze sentiment with OpenAI gpt-4o-mini → In memory
4. Build sentiment matrix (7 days x features) → In memory
5. Train XGBoost classifier → In memory
6. Output prediction result → Console

**NO DATA FOLDER** - Everything stays in memory until we verify it works.

---

## 2. PROJECT STRUCTURE (PHASE 1 - MINIMAL)

```
juve/
├── agents/
│   ├── __init__.py
│   ├── price_agent.py             # Fetches BTC prices from Binance
│   ├── news_agent.py              # Fetches news from Perplexity
│   └── sentiment_agent.py         # Analyzes sentiment with OpenAI
│
├── services/
│   ├── __init__.py
│   ├── binance_service.py         # Binance API client
│   ├── perplexity_service.py      # Perplexity API client
│   └── openai_service.py          # OpenAI API client
│
├── models/
│   ├── __init__.py
│   └── schemas.py                 # Pydantic data models
│
├── ml/
│   ├── __init__.py
│   ├── feature_engineering.py     # Builds feature matrix
│   └── trainer.py                 # Trains XGBoost, returns prediction
│
├── assistant/
│   ├── __init__.py
│   └── financial_assistant.py     # Chat interface
│
├── config/
│   ├── __init__.py
│   └── settings.py                # Loads .env
│
├── utils/
│   ├── __init__.py
│   └── logger.py                  # Simple logging
│
├── plan/
│   └── MAIN_PLAN.md
│
├── main.py                        # Runs full pipeline, prints results
├── requirements.txt
├── .env                           # API keys (exists)
└── .gitignore
```

**Total Files:** 16 Python files + main.py

---

## 3. DATA FLOW (ALL IN MEMORY)

```
┌─────────────────────────────────────────────────────────────┐
│                    STEP 1: FETCH DATA                        │
├─────────────────────────────────────────────────────────────┤
│                                                              │
│  Binance API ──► price_agent.py ──► List[DailyPrice]        │
│                     (168 hourly candles → 7 daily)          │
│                                                              │
│  Perplexity API ──► news_agent.py ──► List[DailyNews]       │
│                     (7 queries, one per day)                 │
│                                                              │
└─────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────┐
│                  STEP 2: SENTIMENT ANALYSIS                  │
├─────────────────────────────────────────────────────────────┤
│                                                              │
│  List[DailyNews] ──► OpenAI API ──► List[DailySentiment]    │
│                                                              │
│  For each day, extract:                                      │
│    - politics_sentiment (-1.0 to 1.0)                       │
│    - fed_sentiment (-1.0 to 1.0)                            │
│    - trader_sentiment (-1.0 to 1.0)                         │
│    - bitcoin_sentiment (-1.0 to 1.0)                        │
│    - overall_sentiment (weighted average)                    │
│                                                              │
└─────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────┐
│                 STEP 3: BUILD FEATURE MATRIX                 │
├─────────────────────────────────────────────────────────────┤
│                                                              │
│  Merge price + sentiment by date:                            │
│                                                              │
│  | Date  | Close | Vol | Buy/Sell | Pol | Fed | Trd | BTC | │
│  |-------|-------|-----|----------|-----|-----|-----|-----| │
│  | 01-27 | 45000 | 1.2B| 0.55     |-0.3 | 0.1 | 0.4 | 0.2 | │
│  | 01-28 | 45500 | 1.1B| 0.52     | 0.2 | 0.0 | 0.3 | 0.1 | │
│  | ...   | ...   | ... | ...      | ... | ... | ... | ... | │
│                                                              │
│  Add target: next_day_direction (UP/DOWN/NEUTRAL)           │
│                                                              │
└─────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────┐
│                  STEP 4: TRAIN & PREDICT                     │
├─────────────────────────────────────────────────────────────┤
│                                                              │
│  X = feature_matrix[:-1]  (first 6 days)                    │
│  y = directions[:-1]      (known outcomes)                  │
│                                                              │
│  XGBoost.fit(X, y)                                          │
│                                                              │
│  prediction = XGBoost.predict(latest_day_features)          │
│                                                              │
│  OUTPUT: "Tomorrow BTC will go UP/DOWN/NEUTRAL"             │
│          "Confidence: 72%"                                   │
│          "Key factors: fed_sentiment, volume, ..."          │
│                                                              │
└─────────────────────────────────────────────────────────────┘
```

---

## 4. COMPONENT SPECIFICATIONS

### 4.1 config/settings.py
```python
from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    # API Keys (loaded from .env)
    openai_api_key: str
    perplexity_api_key: str
    binance_api_key: str
    binance_secret_key: str

    # Model settings
    perplexity_model: str = "sonar"
    openai_model: str = "gpt-4o-mini"

    # Data settings
    fetch_days: int = 7

    class Config:
        env_file = ".env"

settings = Settings()
```

### 4.2 services/binance_service.py
```python
from binance import Client
from config.settings import settings

class BinanceService:
    """Binance API using official python-binance library."""

    def __init__(self):
        self.client = Client(
            api_key=settings.binance_api_key,
            api_secret=settings.binance_secret_key
        )

    def get_klines(self, symbol="BTCUSDT", interval="1h", limit=168):
        """Fetch 168 hourly candles (7 days)."""
        # Client.KLINE_INTERVAL_1HOUR = "1h"
        klines = self.client.get_klines(
            symbol=symbol,
            interval=Client.KLINE_INTERVAL_1HOUR,
            limit=limit
        )
        return klines

    def get_historical_klines(self, symbol="BTCUSDT", interval="1h", start_str="7 days ago UTC"):
        """Fetch historical klines using date string."""
        klines = self.client.get_historical_klines(
            symbol=symbol,
            interval=interval,
            start_str=start_str
        )
        return klines

    def get_current_price(self, symbol="BTCUSDT"):
        """Get current BTC price."""
        ticker = self.client.get_symbol_ticker(symbol=symbol)
        return float(ticker["price"])

    def get_24h_ticker(self, symbol="BTCUSDT"):
        """Get 24hr stats."""
        return self.client.get_ticker(symbol=symbol)
```

### 4.3 services/perplexity_service.py
```python
from perplexity import Perplexity
from config.settings import settings

class PerplexityService:
    """Perplexity API using official perplexityai library."""

    def __init__(self):
        self.client = Perplexity(api_key=settings.perplexity_api_key)

    def fetch_daily_news(self, date: str) -> str:
        """Fetch news for a specific date using chat completions."""
        prompt = f"""Date: {date}

Provide news for this date that could affect Bitcoin price:

1. **US Politics**: Top political news affecting financial markets
2. **Federal Reserve**: Fed announcements, rate decisions, member statements
3. **Crypto Traders**: Major trader opinions (Michael Saylor, etc.)
4. **Bitcoin News**: BTC-specific news, ETF flows, adoption

For each item: headline, 2-sentence summary, impact (positive/negative/neutral)
"""
        response = self.client.chat.completions.create(
            messages=[{"role": "user", "content": prompt}],
            model=settings.perplexity_model  # "sonar"
        )
        return response.choices[0].message.content

    def search_news(self, query: str, max_results: int = 5):
        """Search for news using Perplexity search API."""
        search = self.client.search.create(
            query=query,
            max_results=max_results
        )
        return search.results
```

### 4.4 services/openai_service.py
```python
from openai import OpenAI
import json
from config.settings import settings

class OpenAIService:
    def __init__(self):
        self.client = OpenAI(api_key=settings.openai_api_key)

    def analyze_sentiment(self, news_text: str) -> dict:
        """Analyze news and return sentiment scores by category."""
        response = self.client.chat.completions.create(
            model=settings.openai_model,
            messages=[
                {"role": "system", "content": """Analyze the news text and return JSON with sentiment scores.
Each score should be -1.0 (very negative) to 1.0 (very positive).
Return: {
    "politics_score": float,
    "fed_score": float,
    "trader_score": float,
    "bitcoin_score": float,
    "overall_score": float,
    "explanation": "brief explanation"
}"""},
                {"role": "user", "content": news_text}
            ],
            response_format={"type": "json_object"},
            temperature=0.3
        )
        return json.loads(response.choices[0].message.content)
```

### 4.5 models/schemas.py
```python
from pydantic import BaseModel
from datetime import date
from typing import Optional
from enum import Enum

class PriceDirection(str, Enum):
    UP = "UP"
    DOWN = "DOWN"
    NEUTRAL = "NEUTRAL"

class DailyPrice(BaseModel):
    date: date
    open: float
    high: float
    low: float
    close: float
    volume: float
    buy_volume: float
    sell_volume: float
    price_change_pct: float
    volatility: float
    buy_sell_ratio: float

class DailySentiment(BaseModel):
    date: date
    politics_sentiment: float = 0.0
    fed_sentiment: float = 0.0
    trader_sentiment: float = 0.0
    bitcoin_sentiment: float = 0.0
    overall_sentiment: float = 0.0
    raw_news: str = ""

class DailyFeatures(BaseModel):
    date: date
    # Price features
    close: float
    volume: float
    price_change_pct: float
    volatility: float
    buy_sell_ratio: float
    # Sentiment features
    politics_sentiment: float
    fed_sentiment: float
    trader_sentiment: float
    bitcoin_sentiment: float
    overall_sentiment: float
    # Target
    next_day_direction: Optional[PriceDirection] = None

class PredictionResult(BaseModel):
    prediction_date: date
    predicted_direction: PriceDirection
    confidence: float
    feature_importance: dict
    explanation: str
```

### 4.6 agents/price_agent.py
```python
from datetime import datetime
from collections import defaultdict
from services.binance_service import BinanceService
from models.schemas import DailyPrice

class PriceAgent:
    """Fetches and processes Bitcoin price data from Binance."""

    def __init__(self):
        self.service = BinanceService()

    def fetch_and_process(self, days: int = 7) -> list[DailyPrice]:
        """Fetch hourly data and aggregate to daily.

        Uses official python-binance library.
        Kline response format: [open_time, open, high, low, close, volume,
                                close_time, quote_volume, trades,
                                taker_buy_base, taker_buy_quote, ignore]
        """
        # Fetch using official library
        raw_klines = self.service.get_klines(
            symbol="BTCUSDT",
            interval="1h",
            limit=days * 24
        )

        # Group by day
        daily_groups = defaultdict(list)
        for k in raw_klines:
            # k[0] = open_time in milliseconds
            dt = datetime.fromtimestamp(k[0] / 1000)
            daily_groups[dt.date()].append(k)

        # Aggregate to daily
        daily_prices = []
        for day, candles in sorted(daily_groups.items()):
            opens = [float(c[1]) for c in candles]
            highs = [float(c[2]) for c in candles]
            lows = [float(c[3]) for c in candles]
            closes = [float(c[4]) for c in candles]
            volumes = [float(c[5]) for c in candles]
            buy_vols = [float(c[9]) for c in candles]  # taker_buy_base_volume

            daily = DailyPrice(
                date=day,
                open=opens[0],
                high=max(highs),
                low=min(lows),
                close=closes[-1],
                volume=sum(volumes),
                buy_volume=sum(buy_vols),
                sell_volume=sum(volumes) - sum(buy_vols),
                price_change_pct=((closes[-1] - opens[0]) / opens[0]) * 100,
                volatility=((max(highs) - min(lows)) / opens[0]) * 100,
                buy_sell_ratio=sum(buy_vols) / sum(volumes) if sum(volumes) > 0 else 0.5
            )
            daily_prices.append(daily)

        return daily_prices
```

### 4.7 agents/news_agent.py
```python
from datetime import date, timedelta
from services.perplexity_service import PerplexityService

class NewsAgent:
    """Fetches news using official perplexityai library."""

    def __init__(self):
        self.service = PerplexityService()

    def fetch_weekly_news(self, end_date: date, days: int = 7) -> list[dict]:
        """Fetch news for each day in the range.

        Uses Perplexity chat.completions.create() with sonar model.
        """
        news_list = []
        current = end_date - timedelta(days=days - 1)

        while current <= end_date:
            print(f"Fetching news for {current}...")
            # Uses official perplexityai library
            content = self.service.fetch_daily_news(current.isoformat())
            news_list.append({
                "date": current,
                "content": content
            })
            current += timedelta(days=1)

        return news_list
```

### 4.8 agents/sentiment_agent.py
```python
from services.openai_service import OpenAIService
from models.schemas import DailySentiment

class SentimentAgent:
    def __init__(self):
        self.service = OpenAIService()

    def analyze_all(self, news_list: list[dict]) -> list[DailySentiment]:
        """Analyze sentiment for all days."""
        sentiments = []

        for day_news in news_list:
            print(f"Analyzing sentiment for {day_news['date']}...")
            result = self.service.analyze_sentiment(day_news["content"])

            sentiment = DailySentiment(
                date=day_news["date"],
                politics_sentiment=result.get("politics_score", 0.0),
                fed_sentiment=result.get("fed_score", 0.0),
                trader_sentiment=result.get("trader_score", 0.0),
                bitcoin_sentiment=result.get("bitcoin_score", 0.0),
                overall_sentiment=result.get("overall_score", 0.0),
                raw_news=day_news["content"]
            )
            sentiments.append(sentiment)

        return sentiments
```

### 4.9 ml/feature_engineering.py
```python
from models.schemas import DailyPrice, DailySentiment, DailyFeatures, PriceDirection
import numpy as np

class FeatureEngineer:
    DIRECTION_THRESHOLD = 1.0  # 1% = UP, -1% = DOWN

    def build_feature_matrix(
        self,
        prices: list[DailyPrice],
        sentiments: list[DailySentiment]
    ) -> list[DailyFeatures]:
        """Merge price and sentiment into feature matrix."""
        # Create lookups
        price_by_date = {p.date: p for p in prices}
        sentiment_by_date = {s.date: s for s in sentiments}

        # Common dates
        dates = sorted(set(price_by_date.keys()) & set(sentiment_by_date.keys()))

        features = []
        for i, dt in enumerate(dates):
            price = price_by_date[dt]
            sentiment = sentiment_by_date[dt]

            # Calculate next day direction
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

    def to_numpy(self, features: list[DailyFeatures]):
        """Convert to numpy arrays for ML."""
        valid = [f for f in features if f.next_day_direction is not None]

        X = np.array([[
            f.close, f.volume, f.price_change_pct, f.volatility, f.buy_sell_ratio,
            f.politics_sentiment, f.fed_sentiment, f.trader_sentiment,
            f.bitcoin_sentiment, f.overall_sentiment
        ] for f in valid])

        direction_map = {PriceDirection.DOWN: 0, PriceDirection.NEUTRAL: 1, PriceDirection.UP: 2}
        y = np.array([direction_map[f.next_day_direction] for f in valid])

        return X, y, [f.date for f in valid]
```

### 4.10 ml/trainer.py
```python
from xgboost import XGBClassifier
from sklearn.metrics import accuracy_score
import numpy as np
from models.schemas import PredictionResult, PriceDirection, DailyFeatures

class ModelTrainer:
    FEATURE_NAMES = [
        "close", "volume", "price_change_pct", "volatility", "buy_sell_ratio",
        "politics_sentiment", "fed_sentiment", "trader_sentiment",
        "bitcoin_sentiment", "overall_sentiment"
    ]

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

    def train_and_predict(self, X: np.ndarray, y: np.ndarray, latest_features: DailyFeatures) -> PredictionResult:
        """Train on historical data and predict for latest day."""
        # Train
        self.model.fit(X, y)

        # Predict on training data for validation
        y_pred = self.model.predict(X)
        accuracy = accuracy_score(y, y_pred)
        print(f"Training accuracy: {accuracy:.2%}")

        # Predict for tomorrow
        X_latest = np.array([[
            latest_features.close, latest_features.volume,
            latest_features.price_change_pct, latest_features.volatility,
            latest_features.buy_sell_ratio, latest_features.politics_sentiment,
            latest_features.fed_sentiment, latest_features.trader_sentiment,
            latest_features.bitcoin_sentiment, latest_features.overall_sentiment
        ]])

        pred_class = self.model.predict(X_latest)[0]
        pred_proba = self.model.predict_proba(X_latest)[0]

        direction_map = {0: PriceDirection.DOWN, 1: PriceDirection.NEUTRAL, 2: PriceDirection.UP}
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
```

### 4.11 main.py
```python
"""
Bitcoin Price Prediction System - Phase 1
Runs entire pipeline in memory, outputs prediction.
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

    # Step 1: Fetch prices
    print("\n[1/5] Fetching Bitcoin prices from Binance...")
    price_agent = PriceAgent()
    prices = price_agent.fetch_and_process(days=7)
    print(f"Got {len(prices)} days of price data")
    for p in prices:
        print(f"  {p.date}: ${p.close:,.2f} ({p.price_change_pct:+.2f}%)")

    # Step 2: Fetch news
    print("\n[2/5] Fetching news from Perplexity...")
    news_agent = NewsAgent()
    news_list = news_agent.fetch_weekly_news(end_date=date.today(), days=7)
    print(f"Got news for {len(news_list)} days")

    # Step 3: Analyze sentiment
    print("\n[3/5] Analyzing sentiment with OpenAI...")
    sentiment_agent = SentimentAgent()
    sentiments = sentiment_agent.analyze_all(news_list)
    print("Sentiment scores:")
    for s in sentiments:
        print(f"  {s.date}: overall={s.overall_sentiment:+.2f}, fed={s.fed_sentiment:+.2f}, btc={s.bitcoin_sentiment:+.2f}")

    # Step 4: Build feature matrix
    print("\n[4/5] Building feature matrix...")
    engineer = FeatureEngineer()
    features = engineer.build_feature_matrix(prices, sentiments)
    X, y, dates = engineer.to_numpy(features)
    print(f"Feature matrix: {X.shape[0]} samples x {X.shape[1]} features")

    # Step 5: Train and predict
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
    for name, imp in sorted(result.feature_importance.items(), key=lambda x: x[1], reverse=True)[:5]:
        print(f"  {name}: {imp:.3f}")
    print("=" * 60)

if __name__ == "__main__":
    main()
```

---

## 5. DEPENDENCIES (requirements.txt)

```
# Official API Libraries
python-binance>=1.0.19
perplexityai>=0.1.0
openai>=1.12.0

# Data Processing
numpy>=1.26.0
pydantic>=2.6.0
pydantic-settings>=2.2.0

# Machine Learning
xgboost>=2.0.0
scikit-learn>=1.4.0

# Utilities
python-dotenv>=1.0.0
```

---

## 6. IMPLEMENTATION ORDER

| Step | File | Description |
|------|------|-------------|
| 1 | `config/settings.py` | Load API keys from .env |
| 2 | `models/schemas.py` | Define data structures |
| 3 | `services/binance_service.py` | Binance API client |
| 4 | `services/perplexity_service.py` | Perplexity API client |
| 5 | `services/openai_service.py` | OpenAI API client |
| 6 | `agents/price_agent.py` | Fetch and process prices |
| 7 | `agents/news_agent.py` | Fetch news |
| 8 | `agents/sentiment_agent.py` | Analyze sentiment |
| 9 | `ml/feature_engineering.py` | Build feature matrix |
| 10 | `ml/trainer.py` | Train XGBoost, predict |
| 11 | `main.py` | Run full pipeline |
| 12 | `assistant/financial_assistant.py` | Chat interface (last) |

---

## 7. VERIFICATION

### Install Dependencies:
```bash
cd c:\Users\kozan\Desktop\inter\juve
.\venv\Scripts\activate
pip install python-binance perplexityai openai xgboost scikit-learn numpy pydantic pydantic-settings python-dotenv
```

### Test Individual Services:
```python
# Test Binance (python-binance)
from binance import Client
client = Client(api_key, api_secret)
print(client.get_symbol_ticker(symbol="BTCUSDT"))

# Test Perplexity (perplexityai)
from perplexity import Perplexity
client = Perplexity(api_key=api_key)
response = client.chat.completions.create(
    messages=[{"role": "user", "content": "What is Bitcoin?"}],
    model="sonar"
)
print(response.choices[0].message.content)

# Test OpenAI
from openai import OpenAI
client = OpenAI(api_key=api_key)
response = client.chat.completions.create(
    model="gpt-4o-mini",
    messages=[{"role": "user", "content": "Test"}]
)
print(response.choices[0].message.content)
```

### Run Full Pipeline:
```bash
python main.py
```

### Expected Output:
```
============================================================
BITCOIN PRICE PREDICTION SYSTEM - PHASE 1
============================================================

[1/5] Fetching Bitcoin prices from Binance...
Got 7 days of price data
  2026-01-27: $45,000.00 (+1.23%)
  2026-01-28: $45,500.00 (+1.11%)
  ...

[2/5] Fetching news from Perplexity...
Fetching news for 2026-01-27...
...

[3/5] Analyzing sentiment with OpenAI...
Sentiment scores:
  2026-01-27: overall=+0.15, fed=+0.10, btc=+0.20
  ...

[4/5] Building feature matrix...
Feature matrix: 6 samples x 10 features

[5/5] Training model and predicting...
Training accuracy: 83.33%

============================================================
PREDICTION RESULT
============================================================
Date: 2026-02-02
Prediction: Bitcoin will go UP tomorrow
Confidence: 72.5%
Explanation: Key factors: fed_sentiment, volume, bitcoin_sentiment
============================================================
```

---

## 8. SENTIMENT MATRIX (EXAMPLE OUTPUT)

| Date | Close | Volume | Buy/Sell | Politics | Fed | Trader | BTC | Overall | Direction |
|------|-------|--------|----------|----------|-----|--------|-----|---------|-----------|
| 2026-01-27 | 45000 | 1.2B | 0.55 | -0.30 | +0.10 | +0.40 | +0.20 | +0.10 | UP |
| 2026-01-28 | 45500 | 1.1B | 0.52 | +0.20 | +0.00 | +0.30 | +0.10 | +0.15 | DOWN |
| 2026-01-29 | 45200 | 1.0B | 0.51 | +0.10 | -0.20 | +0.20 | +0.00 | +0.02 | NEUTRAL |
| 2026-01-30 | 45300 | 0.9B | 0.48 | -0.10 | +0.30 | +0.10 | +0.25 | +0.14 | UP |
| 2026-01-31 | 46000 | 1.3B | 0.58 | +0.00 | +0.20 | +0.50 | +0.40 | +0.28 | UP |
| 2026-02-01 | 46800 | 1.4B | 0.60 | +0.15 | +0.10 | +0.35 | +0.30 | +0.23 | ? |
| 2026-02-02 | 47200 | 1.2B | 0.55 | +0.20 | +0.15 | +0.40 | +0.35 | +0.28 | PREDICT |

---

## 9. NOTES

1. **No file persistence** - Everything in memory
2. **API keys ready** - Already in .env
3. **Date range**: 2026-01-27 to 2026-02-02 (7 days)
4. **Direction threshold**: ±1% price change
5. **Model**: XGBoost classifier (3 classes: UP/DOWN/NEUTRAL)
6. **After verification works** - Add data persistence in Phase 2
