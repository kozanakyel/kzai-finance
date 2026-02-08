# KZAI Finance

KZAI Finance is an async crypto market pipeline that collects price data, generates daily news summaries, runs sentiment analysis, and builds ML features for price direction prediction. It uses a SQLite cache to avoid repeated LLM calls and can be upgraded to PostgreSQL later.

## Highlights
- Async pipeline with cache-first data access
- SQLite storage with a Unit of Work pattern
- Modular agents for prices, news, and sentiment
- ML feature engineering and XGBoost training

## Architecture
```mermaid
flowchart LR
    subgraph Sources
        BINANCE[Binance API]
        PERP[Perplexity API]
        OPENAI[OpenAI API]
    end

    subgraph Agents
        PA[PriceAgent]
        NA[NewsAgent]
        SA[SentimentAgent]
    end

    subgraph Storage
        DB[(SQLite: data/finance.db)]
        UOW[Unit of Work]
        REPO[Repositories]
    end

    subgraph ML
        FE[FeatureEngineer]
        TR[ModelTrainer]
    end

    BINANCE -->|klines| PA
    PERP -->|chat| NA
    OPENAI -->|chat| SA

    PA <-->|prices| REPO
    NA <-->|news| REPO
    SA <-->|sentiments| REPO

    REPO --> UOW --> DB

    PA --> FE
    NA --> FE
    SA --> FE
    FE --> TR
```

## Data Model
```mermaid
erDiagram
    PRICES {
        TEXT symbol PK
        TEXT date PK
        REAL open
        REAL high
        REAL low
        REAL close
        REAL volume
        REAL buy_volume
        REAL sell_volume
        REAL price_change_pct
        REAL volatility
        REAL buy_sell_ratio
    }
    NEWS {
        TEXT symbol PK
        TEXT date PK
        TEXT content
    }
    SENTIMENTS {
        TEXT symbol PK
        TEXT date PK
        REAL politics_sentiment
        REAL fed_sentiment
        REAL trader_sentiment
        REAL bitcoin_sentiment
        REAL overall_sentiment
        TEXT raw_news
        TEXT explanation
    }
```

## Project Layout
- `agents/`: pipeline agents (price, news, sentiment)
- `services/`: infra-only API wrappers for LLM and Binance
- `storage/`: SQLite schema, repositories, and unit of work
- `ml/`: feature engineering and model training
- `tests/`: pytest test suite

## Setup
1) Install dependencies:
```bash
python -m pip install -r requirements.txt
```

2) Create a `.env` file in the project root with your API keys:
```bash
OPENAI_API_KEY=...
PERPLEXITY_API_KEY=...
BINANCE_API_KEY=...
BINANCE_SECRET_KEY=...
```

## Run
```bash
python main.py --symbol BTCUSDT --days 7
```

## Tests
```bash
python -m pytest
```

## Notes
- The pipeline is cache-first: if data exists in SQLite, LLM calls are skipped.
- SQLite path defaults to `data/finance.db` and can be changed via `DATABASE_PATH`.
