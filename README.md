# KZAI Finance — Institutional Crypto Intelligence Platform

> AI-powered daily financial reporting for digital asset markets.
> Combines real-time market data, LLM-driven research, XGBoost prediction, and professional report generation in a single automated pipeline.

---

## Overview

KZAI Finance is a modular, production-grade system that produces Bloomberg-style daily financial reports for cryptocurrency assets. For each report, the system:

1. Fetches OHLCV price data and computes technical features
2. Gathers breaking news via Perplexity Sonar (real-time web)
3. Scores sentiment across 5 buckets using a calibrated LLM
4. Trains an XGBoost classifier to predict next-day price direction
5. Researches live web evidence via OpenAI search + Tavily + BrightData
6. Generates institutional-quality narrative sections via gpt-5-mini
7. Renders professional PDF and Markdown reports with 5 charts

---

## Architecture

Three-layer modular architecture with strict separation of concerns:

```
┌──────────────────────────────────────────────────────────────────┐
│  core/   — Domain models, interfaces, settings                   │
│           No external dependencies. All contracts defined here.  │
├──────────────────────────────────────────────────────────────────┤
│  infra/  — External service adapters                             │
│           Binance · OpenAI · Perplexity · Tavily · BrightData    │
│           PostgreSQL (SQLAlchemy async) · pgvector               │
├──────────────────────────────────────────────────────────────────┤
│  ai/     — Orchestration agents · ML pipeline · Report engine    │
│           Agents · Chains · LLM services · Report rendering      │
└──────────────────────────────────────────────────────────────────┘
```

---

## Report Generation Pipeline

### Sequence Diagram

```mermaid
sequenceDiagram
    participant CLI as main.py
    participant DRC as DailyReportChain
    participant CAC as CryptoAnalysisChain
    participant PA as PriceAgent
    participant NA as NewsAgent
    participant SA as SentimentAgent
    participant FE as FeatureEngineer
    participant MT as ModelTrainer (XGBoost)
    participant RA as ReportAgent
    participant RRS as ReportResearchService
    participant RWS as ReportWriterLLMService
    participant CB as ChartBuilder
    participant MR as MarkdownRenderer
    participant PDF as PdfRenderer

    CLI->>DRC: run(symbol, date, lookback_days)
    DRC->>CAC: run_analysis(symbol, date, days)
    CAC->>PA: fetch_prices(symbol, days)
    PA-->>CAC: DailyPrice[]
    CAC->>NA: fetch_news(symbol, days)
    NA-->>CAC: NewsItem[]
    CAC->>SA: analyze_sentiment(news_items)
    SA-->>CAC: DailySentiment[]
    CAC->>FE: build_features(prices, sentiments)
    FE-->>CAC: DailyFeatures[]
    CAC->>MT: train_and_predict(features)
    MT-->>CAC: PredictionResult
    CAC-->>DRC: AnalysisResult dict
    DRC->>RA: create_report(request, analysis)
    RA->>RRS: research(symbol, date, latest_close)
    Note over RRS: OpenAI web search → Tavily → BrightData fallback
    RRS-->>RA: EvidenceBundle (8 sources max)
    RA->>RWS: generate(snapshot, evidence)
    Note over RWS: gpt-5-mini with Bloomberg-style few-shot prompt
    RWS-->>RA: DailyReportResponse (6 sections + risk + scenarios)
    RA->>CB: build(report, output_dir)
    Note over CB: 5 charts: price+MAs+BB, sentiment, feature importance, RSI, scenarios
    CB-->>RA: ChartArtifact[]
    RA->>MR: write(report, output_dir)
    MR-->>RA: report.md
    RA->>PDF: write(report, output_dir)
    PDF-->>RA: report.pdf
    RA-->>DRC: DailyFinancialReport
    DRC-->>CLI: paths + metadata
```

### Pipeline Flow (Human-Readable)

```
┌─────────────────────────────────────────────────────────────┐
│                    DATA COLLECTION                          │
│  Binance REST → OHLCV klines (hourly, aggregated to daily)  │
│  Perplexity Sonar → structured news brief (5 categories)    │
│  Results cached in PostgreSQL                               │
└────────────────────────┬────────────────────────────────────┘
                         ↓
┌─────────────────────────────────────────────────────────────┐
│               ANALYSIS & ML PREDICTION                      │
│  OpenAI gpt-5-mini → sentiment scores (5 buckets, -1 to +1) │
│  FeatureEngineer → 10-feature matrix (price + sentiment)    │
│  XGBoost → UP / DOWN / NEUTRAL prediction + confidence      │
└────────────────────────┬────────────────────────────────────┘
                         ↓
┌─────────────────────────────────────────────────────────────┐
│                WEB EVIDENCE RESEARCH                        │
│  OpenAI web_search tool → live citations with metadata      │
│  Tavily search + extract → financial content extraction     │
│  BrightData Web Unlocker → paywalled content fallback       │
│  Deduplication + ranking → EvidenceBundle (8 sources max)   │
└────────────────────────┬────────────────────────────────────┘
                         ↓
┌─────────────────────────────────────────────────────────────┐
│              LLM REPORT GENERATION                          │
│  MarketSnapshot + EvidenceBundle → gpt-5-mini               │
│  Bloomberg-style few-shot system prompt                     │
│  Output: 6 sections + risk matrix + scenarios + citations   │
└────────────────────────┬────────────────────────────────────┘
                         ↓
┌─────────────────────────────────────────────────────────────┐
│                    RENDERING                                │
│  ChartBuilder → 5 matplotlib PNG charts (160 DPI)          │
│  MarkdownRenderer → report.md                              │
│  PdfRenderer → report.pdf (navy theme, page headers)       │
│  manifest.json → artifact paths + metadata                  │
└─────────────────────────────────────────────────────────────┘
```

---

## Domain Model

```mermaid
classDiagram
    class DailyReportRequest {
        +symbol: str
        +report_date: date
        +lookback_days: int
        +formats: list[str]
        +max_sources: int
        +output_dir: str
    }

    class MarketSnapshot {
        +symbol: str
        +asset: str
        +report_date: date
        +prices: DailyPrice[]
        +news: NewsItem[]
        +sentiments: DailySentiment[]
        +features: DailyFeatures[]
        +prediction: PredictionResult
        +latest_price: DailyPrice
        +warnings: list[str]
    }

    class DailyFinancialReport {
        +request: DailyReportRequest
        +snapshot: MarketSnapshot
        +evidence: EvidenceBundle
        +sections: dict[str, ReportSection]
        +risk_matrix: RiskMatrixItem[]
        +scenarios: ScenarioItem[]
        +charts: ChartArtifact[]
        +citations: CitationEntry[]
        +markdown_path: Path
        +pdf_path: Path
        +generated_at: datetime
    }

    class PredictionResult {
        +prediction_date: date
        +predicted_direction: PriceDirection
        +confidence: float
        +feature_importance: dict
        +explanation: str
    }

    class EvidenceBundle {
        +items: EvidenceItem[]
        +warnings: list[str]
    }

    class EvidenceItem {
        +url: str
        +title: str
        +source: str
        +summary: str
        +published_at: str
    }

    DailyFinancialReport --> DailyReportRequest
    DailyFinancialReport --> MarketSnapshot
    DailyFinancialReport --> EvidenceBundle
    MarketSnapshot --> PredictionResult
    EvidenceBundle --> EvidenceItem
```

---

## Tool Inventory

| Tool | Provider | Purpose | Location |
| :--- | :--- | :--- | :--- |
| Price Data | Binance REST API | Historical OHLCV klines (hourly → daily aggregation) | `infra/services/binance_service.py` |
| News Research | Perplexity Sonar | Real-time structured news brief (5 categories) | `infra/llm/perplexity_service.py` |
| Web Search | OpenAI `web_search` tool | Live evidence gathering with source citations | `infra/llm/openai_service.py` |
| Web Search (fallback) | Tavily API | Financial content search + full-page extraction | `infra/services/tavily_service.py` |
| Web Scraping | BrightData Web Unlocker | Paywalled and JS-rendered content extraction | `infra/services/brightdata_service.py` |
| YouTube Transcripts | BrightData YouTube API | Crypto analyst video transcript extraction | `infra/services/brightdata_youtube_service.py` |
| LLM — Report Writing | OpenAI gpt-5-mini | Sentiment scoring + institutional report generation | `infra/llm/openai_service.py` |
| LLM — News | Perplexity sonar | Real-time web-grounded news summarization | `infra/llm/perplexity_service.py` |
| LLM — Fast Inference | Groq llama-3.3-70b | Low-latency LLM fallback option | `infra/llm/groq_service.py` |
| Vector Search | pgvector (Supabase) | Semantic document/news retrieval | `infra/db/vector_repository.py` |
| ML Prediction | XGBoost | Next-day BTC direction classification (UP/DOWN/NEUTRAL) | `ai/ml/trainer.py` |

---

## Key File Map

```
juve/
├── ai/
│   ├── agents/
│   │   ├── price_agent.py          # Binance OHLCV fetch + cache
│   │   ├── news_agent.py           # Perplexity news fetch + cache
│   │   ├── sentiment_agent.py      # OpenAI sentiment scoring
│   │   └── report_agent.py         # Report orchestrator
│   ├── chains/
│   │   ├── crypto_analysis_chain.py  # prices → news → sentiment → ML
│   │   └── daily_report_chain.py     # analysis + report generation
│   ├── ml/
│   │   ├── feature_engineering.py  # 10-feature matrix builder
│   │   └── trainer.py              # XGBoost train + predict
│   ├── prompts/crypto/
│   │   ├── news_prompt.py          # Perplexity research brief prompt
│   │   ├── sentiment_prompt.py     # Calibrated sentiment scoring prompt
│   │   └── report_writer_prompt.py # Bloomberg-style report prompt
│   ├── services/reporting/
│   │   ├── report_research_service.py  # Evidence gathering
│   │   └── report_writer_llm_service.py # LLM narration
│   └── config/ai_settings.py       # LLM service configurations
│
├── core/
│   ├── domain/
│   │   ├── entities.py             # DailyPrice, NewsItem, DailySentiment
│   │   └── reporting.py            # Report domain models
│   └── config/settings.py          # App settings (env vars)
│
├── infra/
│   ├── db/
│   │   ├── repositories.py         # Price/News/Sentiment repos
│   │   ├── vector_repository.py    # pgvector semantic search
│   │   └── uow.py                  # Unit of Work pattern
│   ├── llm/
│   │   ├── openai_service.py       # OpenAI adapter (chat, search, tools)
│   │   ├── perplexity_service.py   # Perplexity adapter
│   │   └── groq_service.py         # Groq adapter
│   ├── reporting/
│   │   ├── chart_builder.py        # 5 matplotlib charts
│   │   ├── markdown_renderer.py    # report.md generation
│   │   └── pdf_renderer.py         # report.pdf generation (reportlab)
│   └── services/
│       ├── binance_service.py
│       ├── tavily_service.py
│       ├── brightdata_service.py
│       └── brightdata_youtube_service.py
│
├── outputs/reports/{SYMBOL}/{DATE}/
│   ├── report.md
│   ├── report.pdf
│   ├── manifest.json
│   └── charts/
│       ├── price_volume.png         # Price + SMA7/20 + Bollinger Bands
│       ├── sentiment_trend.png      # All 5 sentiment buckets
│       ├── feature_importance.png   # XGBoost feature importance
│       ├── rsi_indicator.png        # RSI(14) momentum
│       └── scenario_outlook.png     # Bull/Base/Bear probability chart
│
├── main.py                          # CLI entry point
└── requirements.txt
```

---

## Setup

### 1. Install Dependencies

```bash
python -m pip install -r requirements.txt
```

### 2. Configure Environment

Create a `.env` file in the project root:

```env
OPENAI_API_KEY=sk-...
PERPLEXITY_API_KEY=pplx-...
BINANCE_API_KEY=...
BINANCE_SECRET_KEY=...
TAVILY_API_KEY=tvly-...
WEB_UNLOCKER_BRIGHTDATA_API_KEY=...
GROQ_API_KEY=gsk_...
SUPABASE_CONNECTION_STRING=postgresql://postgres:[password]@aws-1-eu-central-1.pooler.supabase.com:5432/postgres
```

### 3. Run Database Migrations

```bash
alembic upgrade head
```

---

## Usage

### Run Full Analysis Pipeline

```bash
python main.py analysis --symbol BTCUSDT --days 30 --date 2026-03-11
```

Output: price history, sentiment scores, XGBoost prediction with feature importance.

### Generate Daily Financial Report

```bash
python main.py report --symbol BTCUSDT --date 2026-03-11 --lookback-days 30 --formats md,pdf
```

Output artifacts in `outputs/reports/BTCUSDT/2026-03-11/`:

| File | Description |
| :--- | :--- |
| `report.md` | Full Markdown report with tables, charts, citations |
| `report.pdf` | Professional PDF with navy theme, page headers |
| `manifest.json` | Report metadata and artifact paths |
| `charts/*.png` | 5 charts: price structure, sentiment, feature importance, RSI, scenarios |

### Default Parameters

| Parameter | Default | Setting |
| :--- | :--- | :--- |
| `--symbol` | `BTCUSDT` | `settings.default_symbol` |
| `--lookback-days` | `30` | `settings.report_default_lookback_days` |
| `--formats` | `md,pdf` | — |
| `--max-sources` | `8` | `settings.report_max_sources` |

---

## Report Structure

Each daily report contains:

| Section | Description |
| :--- | :--- |
| Executive Summary | Single most actionable insight; opens with signal |
| Current Market Metrics | OHLCV + B/S ratio + model prediction |
| Market Overview | Technical structure, volume analysis, support/resistance |
| Sentiment Analysis | All 5 sentiment buckets with divergence analysis |
| News & Macro Catalysts | Evidence-backed macro and crypto catalysts |
| Prediction Outlook | Model signal + invalidation conditions |
| Feature Drivers | Top XGBoost inputs explained in trader language |
| Risk Matrix | 5 risks with monitoring signals |
| Scenarios | Bull / Base / Bear with price targets and probabilities |
| Charts (5) | Price structure, sentiment, feature importance, RSI, scenarios |
| Citations | Ranked evidence sources with directional relevance notes |

---

## Testing

All tests use real data — no mocks:

```bash
python -m pytest
```

Test infrastructure:
- Real Supabase DB connections
- Real API calls (Binance, OpenAI, Perplexity)
- `asyncio_mode = auto` (pytest-asyncio)
- Per-repo fixtures in `tests/conftest.py`

---

## Models Used

| Service | Model | Provider |
| :--- | :--- | :--- |
| News summarization | `sonar` | Perplexity |
| Sentiment scoring | `gpt-5-mini` | OpenAI |
| Report writing | `gpt-5-mini` | OpenAI |
| Evidence research | `gpt-5` (web search) | OpenAI |
| Fast inference | `llama-3.3-70b-versatile` | Groq |
| Direction prediction | XGBoost classifier | Local |

---

*For informational purposes only. Not financial advice.*
