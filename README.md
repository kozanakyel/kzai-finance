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
| Multi-Source News | NewspaperAgent | 6 parallel search tools for cross-source reliability | `ai/agents/newspaper_agent.py` |

---

## Key File Map

```
juve/
├── ai/
│   ├── agents/
│   │   ├── price_agent.py          # Binance OHLCV fetch + cache
│   │   ├── news_agent.py           # Perplexity news fetch + cache
│   │   ├── sentiment_agent.py      # OpenAI sentiment scoring
│   │   ├── report_agent.py         # Report orchestrator
│   │   └── newspaper_agent.py      # Multi-source parallel search (6 tools)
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

## NewspaperAgent — Multi-Source Search Reliability Engine

### Why This Agent Exists

No single search provider tells the full story. Each API has blind spots, biases, and coverage gaps:

| Source | Strength | Weakness |
| :--- | :--- | :--- |
| **Tavily** | Deep article extraction with raw markdown content | Limited to indexed news sites; misses social media |
| **Groq Compound** | Autonomous multi-step web research | Smaller model; can hallucinate on niche topics |
| **OpenAI Web Search** | Strong reasoning over search results | Conservative; may omit speculative or breaking info |
| **Perplexity Sonar** | Real-time web-grounded answers with citations | Summarizes aggressively; loses granular detail |
| **xAI Web Search** | Fast, broad web coverage | Newer service; citation quality varies |
| **xAI X Search** | Direct access to X/Twitter posts and sentiment | Noisy; popularity ≠ accuracy |

By querying **all 6 sources for the same asset on the same date**, the NewspaperAgent enables **cross-source reliability evaluation**: if 4 out of 6 sources report the same event with consistent figures, confidence is high. If only one source mentions something, it's flagged as unverified. This triangulation approach turns raw search results into a reliability-scored evidence base.

### Architecture

The agent follows a 3-step pipeline: **Generate → Search → Aggregate**.

An LLM generates 6 domain-specific queries, each tailored to a dedicated search tool's strengths. All 6 searches execute in parallel via `asyncio.gather()`, and results are unified into a single `NewspaperResult` with full untruncated content.

```mermaid
classDiagram
    class NewspaperAgent {
        -query_service: NewspaperQueryService
        -tavily_service: TavilyService
        -groq_service: GroqService
        -openai_service: OpenAIService
        -perplexity_service: PerplexityService
        -xai_service: XAIService
        +run(symbol, report_date?) NewspaperResult
        -_generate_queries(asset, symbol, report_date) NewspaperQueries
        -_execute_all_searches(queries, asset, report_date) tuple
        -_search_tavily(query, category) SourceResult
        -_search_groq_compound(query, category) SourceResult
        -_search_openai_web(query, category) SourceResult
        -_search_perplexity_sonar(query, category) SourceResult
        -_search_xai_web(query, category) SourceResult
        -_search_xai_x(query, category, asset, report_date) SourceResult
        -_aggregate_results(...) NewspaperResult
    }

    class NewspaperQueryService {
        -config: LLMModelServiceConfig
        +generate_queries(asset, symbol, report_date) NewspaperQueries
    }

    class NewspaperQueries {
        +macro_economic: str?
        +regulatory_political: str?
        +market_analysis: str?
        +geopolitical_global: str?
        +technical_trading: str?
        +social_pulse: str?
    }

    class SourceResult {
        +source_name: str?
        +query_category: str?
        +query: str?
        +content: str?
        +raw_data: Any?
    }

    class NewspaperResult {
        +symbol: str?
        +asset: str?
        +report_date: date?
        +generated_at: datetime
        +queries: NewspaperQueries?
        +source_results: list~SourceResult~
        +warnings: list~str~
        +to_plain_text() str
        +to_news_items() list~NewsItem~
    }

    NewspaperAgent --> NewspaperQueryService : generates queries
    NewspaperAgent --> TavilyService : macro_economic
    NewspaperAgent --> GroqService : regulatory_political
    NewspaperAgent --> OpenAIService : market_analysis
    NewspaperAgent --> PerplexityService : geopolitical_global
    NewspaperAgent --> XAIService : technical_trading + social_pulse
    NewspaperAgent ..> NewspaperResult : produces
    NewspaperResult --> NewspaperQueries
    NewspaperResult --> SourceResult

    class TavilyService {
        +search(query, ...) TavilySearchResult
    }
    class GroqService {
        +create_compound_completion(...) GroqCompoundResult
    }
    class OpenAIService {
        +create_web_search_response(...) WebSearchResult
    }
    class PerplexityService {
        +create_chat_completion(...) str
    }
    class XAIService {
        +create_web_search_response(...) WebSearchResult
        +create_x_search_response(...) XSearchResult
    }
```

### Query-to-Tool Mapping (1:1)

```mermaid
flowchart LR
    LLM["GPT-5-mini<br/>(JSON mode)"] --> Q1["macro_economic"]
    LLM --> Q2["regulatory_political"]
    LLM --> Q3["market_analysis"]
    LLM --> Q4["geopolitical_global"]
    LLM --> Q5["technical_trading"]
    LLM --> Q6["social_pulse"]

    Q1 -->|parallel| T1["🔍 Tavily<br/>Deep news extraction"]
    Q2 -->|parallel| T2["🔍 Groq Compound<br/>Autonomous web research"]
    Q3 -->|parallel| T3["🔍 OpenAI Web Search<br/>Reasoned search"]
    Q4 -->|parallel| T4["🔍 Perplexity Sonar<br/>Real-time web answers"]
    Q5 -->|parallel| T5["🔍 xAI Web Search<br/>Broad web coverage"]
    Q6 -->|parallel| T6["🐦 xAI X Search<br/>Twitter/X posts"]

    T1 --> AGG["NewspaperResult<br/>6 SourceResults<br/>Full untruncated content"]
    T2 --> AGG
    T3 --> AGG
    T4 --> AGG
    T5 --> AGG
    T6 --> AGG
```

### Cross-Source Reliability Evaluation

The key value of querying 6 independent sources is **triangulation**:

```
Source A (Tavily):     "Fed held rates at 4.25% — market rallied"     ✓
Source B (Groq):       "Federal Reserve unchanged at 4.25%"            ✓
Source C (OpenAI):     "FOMC decision: rates steady at 4.25-4.50%"    ✓
Source D (Perplexity): "Fed paused rate hikes, 4.25% maintained"      ✓
Source E (xAI Web):    "Rate decision today: no change"               ✓
Source F (xAI X):      "BTC pumping on Fed news 🚀" (10K likes)      ~ (sentiment only)

→ 5/6 sources confirm the same fact with consistent figures = HIGH CONFIDENCE
→ Social source adds sentiment layer without contradicting facts
```

When sources **disagree**, that's equally valuable — it highlights uncertainty, misinformation, or rapidly evolving situations that need human attention.

### Usage

```python
from ai.agents.newspaper_agent import NewspaperAgent

agent = NewspaperAgent()

# Today's newspaper
result = await agent.run("BTCUSDT")

# Specific date
result = await agent.run("BTCUSDT", report_date="2026-03-28")

# Full text output (no truncation)
print(result.to_plain_text())

# Convert to NewsItem[] for downstream pipelines
news_items = result.to_news_items()
```

### File Locations

| File | Purpose |
| :--- | :--- |
| `ai/agents/newspaper_agent.py` | Main agent — orchestrates queries + 6 parallel searches |
| `ai/services/crypto/newspaper_query_service.py` | LLM wrapper for query generation (JSON mode) |
| `ai/prompts/crypto/newspaper_query_prompt.py` | System prompt with 3 few-shot examples |
| `ai/schemas/crypto/newspaper_response.py` | Pydantic models: `NewspaperQueries`, `SourceResult`, `NewspaperResult` |
| `ai/config/ai_settings.py` | `NEWSPAPER_QUERY_CONFIG` (GPT-5-mini, 2000 tokens) |
| `tests/agent_tests/test_newspaper_agent.py` | Integration test — live API calls, writes results to file |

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
| Newspaper queries | `gpt-5-mini` (JSON mode) | OpenAI |
| Newspaper search | `compound-mini` / `sonar` / `grok-4-1-fast` | Groq / Perplexity / xAI |
| Direction prediction | XGBoost classifier | Local |

---

*For informational purposes only. Not financial advice.*
