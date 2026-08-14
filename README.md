# KZAI Finance — Institutional Crypto Intelligence Platform

> AI-powered daily financial reporting and multi-agent market simulation for digital asset markets.
> Combines real-time market data, LLM-driven research, XGBoost prediction, professional report generation,
> and a full behavioral-finance simulation engine — all in a single automated pipeline.

> [!IMPORTANT]
> **Measured outcome: the prediction layer does not work.** Scored against 32 days of
> real BTC closes, the simulation's directional verdict hit **23.3%** where "say NEUTRAL
> every day" hit **56.7%**, and none of its behavioural aggregates (buy pressure, herding,
> capital flow) correlate with subsequent returns. This repository is published as a
> **negative result with the instrumentation that produced it**, not as a working signal
> product. See **[Measured Results — and Why the Prediction Layer Failed](#measured-results--and-why-the-prediction-layer-failed)**
> before reading the claims below.

---

## Vision: AI Agents That Think Like Market Participants

Traditional quant models ask *what will happen* based on price patterns. KZAI Finance adds a fundamentally different question: **who is in the market, how much capital do they control, and what will they do next?**

Phase 2 introduces a **Financial Market Simulation Engine** — a multi-agent system that models six distinct behavioral archetypes of market participants, each with calibrated population shares and capital weights. These agents reason independently about the same market conditions and their aggregated decisions produce a measurable **Market Pressure Index** — a quantitative signal of buy/sell/hold intent weighted by economic influence.

This is not a sentiment score from social media. It is a structured simulation of **economic behavior under uncertainty**, grounded in behavioral finance and game theory. The intent was a richer, more defensible market view: not just what the indicators say, but what rational and irrational actors are likely to do — and why.

> **That intent was not realised.** The Market Pressure Index described above was measured
> against realized returns and carries no forward information (r ≈ −0.10, p = 0.60). The
> architecture below is documented as built; its measured performance is documented in
> [Measured Results](#measured-results--and-why-the-prediction-layer-failed). Read both.

---

## Overview

KZAI Finance is a modular, production-grade system that produces Bloomberg-style daily financial reports for cryptocurrency assets. For each report, the system:

1. Fetches OHLCV price data via a multi-provider abstraction (yfinance → Binance → CCXT fallback)
2. Gathers breaking news via Perplexity Sonar (real-time web)
3. Scores sentiment across 5 buckets using a calibrated LLM
4. Trains an XGBoost classifier to predict next-day price direction
5. Researches live web evidence via OpenAI search + Tavily + BrightData
6. Generates institutional-quality narrative sections via gpt-5-mini
7. Renders professional PDF and Markdown reports with 5 charts
8. *(Optional)* Runs a behavioral-finance simulation: 6 personality agents + game theory + market maker → `SimulationResult`

---

## Architecture

Three-layer modular architecture with strict separation of concerns — extended in Phase 2 with the simulation sub-system:

```
┌──────────────────────────────────────────────────────────────────┐
│  core/   — Domain models, interfaces, settings                   │
│           IFinancialDataProvider (ABC) · OHLCVBar (normalized)   │
│           No external dependencies. All contracts defined here.  │
├──────────────────────────────────────────────────────────────────┤
│  infra/  — External service adapters                             │
│           BinanceProvider · YFinanceProvider · CCXTProvider      │
│           FallbackDataProvider (auto-chaining)                   │
│           OpenAI · Perplexity · Tavily · BrightData              │
│           PostgreSQL (SQLAlchemy async) · pgvector               │
├──────────────────────────────────────────────────────────────────┤
│  ai/     — Orchestration agents · ML pipeline · Report engine    │
│           Phase 1: PriceAgent · NewsAgent · SentimentAgent       │
│           Phase 2: 6× FinancialPersonalityAgent                  │
│                    PopulationSimulationAgent (no LLM, pure math) │
│                    ScenarioGeneratorAgent · GameTheoristAgent     │
│                    MarketMakerAgent · SimulationReportAgent       │
│           Chains · LLM services · Report rendering               │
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

## Phase 2: Financial Market Simulation Engine

### The Core Idea

Markets are not driven by price alone — they are driven by **people with different beliefs, risk appetites, and capital**. KZAI Finance models six behavioral archetypes drawn from behavioral finance research, each with a calibrated population share and capital weight. Their simulated decisions are aggregated into a quantitative **Market Pressure Result**.

```
Market Pressure = Σ (capital_share × confidence) per action
```

This formula ensures that a Whale (3% of traders, 35% of capital) outweighs 10× as many FOMO Traders (25% of traders, 10% of capital) when confidence levels are equal — price is moved by money, not by headcount.

`capital_share` is a cohort's share of *total* market capital and the shares sum to 1.0, so cohort size is already reflected in it. `population_share` is context for the LLM ("you are 25% of participants"), not an impact multiplier — including it would count size twice and shrink the whale's influence below the cautious investor's. See [docs/plans/002-market-impact-formula.md](docs/plans/002-market-impact-formula.md).

### Personality Profiles

| Type | Population | Capital | Risk | Behavior |
| :--- | :---: | :---: | :---: | :--- |
| FOMO Trader | 25% | 10% | Very High | Chases momentum; highly sensitive to news and social sentiment |
| Methodical Investor | 20% | 30% | Low | Technical analysis; ignores noise; patient accumulation |
| Whale / Accumulator | 3% | 35% | Medium | Contrarian entries; moves markets; patient |
| Cautious Investor | 30% | 15% | Very Low | Defensive; waits for confirmation; reduces risk on volatility |
| Speculator | 15% | 7% | Very High | Short-term trades; technically driven; leveraged positions |
| Panic Seller | 7% | 3% | Extreme | Sells on negative news; amplifies downward pressure |

Population shares sum to 100%. Capital shares sum to 100%.

### Simulation Pipeline

```mermaid
flowchart TD
    SNAP["MarketSnapshot\n(prices, sentiment, prediction, news)"]
    CTX["SimulationContext\n(immutable shared bundle)"]
    SGA["ScenarioGeneratorAgent\nOracleScenarioSet\n3-5 probability-weighted scenarios"]
    P1["FOMO Trader"]
    P2["Methodical Investor"]
    P3["Whale Accumulator"]
    P4["Cautious Investor"]
    P5["Speculator"]
    P6["Panic Seller"]
    POP["PopulationSimulationAgent\n(no LLM — pure math)\nMarketPressureResult"]
    MM["MarketMakerAgent\nMarketMakerDecision\n(liquidity incentives)"]
    GT["GameTheoristAgent\nGameTheoryEvaluation\n(trap detection, payoff matrix)"]
    SRA["SimulationReportAgent\n(no LLM — weighted vote)\nSimulationResult"]

    SNAP --> CTX
    CTX --> SGA
    SGA --> CTX
    CTX --> P1 & P2 & P3 & P4 & P5 & P6
    P1 & P2 & P3 & P4 & P5 & P6 -->|asyncio.gather| POP
    POP --> MM & GT
    MM & GT -->|asyncio.gather| SRA
    POP --> SRA
    SGA --> SRA
    SRA --> RESULT["SimulationResult\nfinal_short_term_bias\nfinal_medium_term_bias\nfinal_confidence\nrisk_warning\ninvalidation_condition"]
```

### Final Bias Vote (SimulationReportAgent)

The `SimulationReportAgent` synthesizes three independent signals into a final bias verdict — **no LLM call**, pure math:

| Signal | Weight | Source |
| :--- | :---: | :--- |
| Population pressure (buy vs sell) | 40% | `PopulationSimulationAgent` |
| Game theory strategic bias | 35% | `GameTheoristAgent` |
| Market maker short-term view | 25% | `MarketMakerAgent` |

### Simulation Data Flow

```mermaid
sequenceDiagram
    participant CLI as main.py
    participant FSC as FinancialSimulationChain
    participant SGA as ScenarioGeneratorAgent
    participant PA6 as 6x PersonalityAgent (parallel)
    participant PSA as PopulationSimulationAgent
    participant MMA as MarketMakerAgent
    participant GTA as GameTheoristAgent
    participant SRA as SimulationReportAgent

    CLI->>FSC: run(snapshot)
    FSC->>SGA: run(context)
    SGA-->>FSC: OracleScenarioSet
    FSC->>PA6: run(context) [asyncio.gather x6]
    PA6-->>FSC: PersonalityDecision[6]
    FSC->>PSA: run(context, decisions)
    PSA-->>FSC: MarketPressureResult (pure math)
    par market maker and game theorist in parallel
        FSC->>MMA: run(context, market_pressure)
        MMA-->>FSC: MarketMakerDecision
    and
        FSC->>GTA: run(context, market_pressure)
        GTA-->>FSC: GameTheoryEvaluation
    end
    FSC->>SRA: run(context, pressure, scenarios, game_theory, market_maker)
    SRA-->>FSC: SimulationResult
    FSC-->>CLI: SimulationResult
```

### SimulationResult Schema

```python
SimulationResult(
    symbol="BTCUSDT",
    simulation_date=date(2026, 1, 15),
    final_short_term_bias="bullish",   # weighted vote of 3 agents
    final_medium_term_bias="neutral",
    final_confidence=0.71,
    invalidation_condition="Close below 90k for 3 consecutive days",
    risk_warning="High volatility — leverage exposure elevated",
    ml_prediction="UP",                # echoed from the context so a stored run
    ml_confidence=0.72,                # can be scored against XGBoost on its own
    latest_price=95000.0,
    market_pressure=MarketPressureResult(
        total_buy_pressure=0.62,
        total_sell_pressure=0.18,
        total_hold_percentage=0.20,
        weighted_capital_flow=0.44,
        dominant_emotion="greed",
        net_market_bias="bullish",
        bias_strength=0.72,
        herding_intensity=0.67,          # |D-S|/N over the 6 archetypes
        herding_direction=0.67,          # +1 = everyone buying, -1 = everyone selling
        capital_weighted_herding=-0.20,  # the same split weighted by capital
    ),                                   # headcount + / capital - = the crowd and
                                         # the capital are on opposite sides
    scenarios=OracleScenarioSet(
        scenarios=[...],              # 3-5 FutureScenario with probability weights
        dominant_scenario="bull",
        overall_confidence=0.70,
    ),
    game_theory=GameTheoryEvaluation(
        trap_type="none",             # "bull_trap" | "bear_trap" | "none"
        trap_probability=0.15,
        short_term_bias="bullish",
        disclaimer="Simulated analysis only...",
    ),
    market_maker=MarketMakerDecision(
        short_term_bias="bullish",
        liquidity_hunt_zone="88000-90000",
        disclaimer="Simulated market maker incentive analysis...",
    ),
)
```

### Price Data Abstraction Layer

All price data flows through the `IFinancialDataProvider` interface, enabling automatic fallback from Binance (blocked in sandboxes) to yfinance to CCXT:

```mermaid
flowchart LR
    PA["PriceAgent\nfetch_and_process()"]
    FP["FallbackDataProvider\ntries providers in order"]
    BIN["BinanceProvider\nbuy/sell split available"]
    YF["YFinanceProvider\nworks in all envs\nbuy/sell = None"]
    CCXT["CCXTProvider\n100+ exchanges"]
    OUT["list[OHLCVBar]\nnormalized output"]

    PA --> FP
    FP -->|1st try| BIN
    FP -->|fallback| YF
    FP -->|last resort| CCXT
    BIN & YF & CCXT --> OUT
```

Symbol mapping is automatic: `BTCUSDT` → `BTC-USD` (Yahoo) or `BTC/USDT` (CCXT). When buy/sell split is unavailable, `buy_sell_ratio` defaults to `1.0` (neutral).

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
| Price Data (primary) | Binance REST API | Historical OHLCV klines (hourly → daily aggregation) | `infra/services/providers/binance_provider.py` |
| Price Data (fallback 1) | yfinance | Works in all environments; no API key needed | `infra/services/providers/yfinance_provider.py` |
| Price Data (fallback 2) | CCXT | 100+ exchanges via public endpoints | `infra/services/providers/ccxt_provider.py` |
| Price Fallback Chain | FallbackDataProvider | Auto-chains providers; raises only when all fail | `infra/services/providers/fallback_provider.py` |
| News Research | Perplexity Sonar | Real-time structured news brief (5 categories) | `infra/llm/perplexity_service.py` |
| Web Search | OpenAI `web_search` tool | Live evidence gathering with source citations | `infra/llm/openai_service.py` |
| Web Search (fallback) | Tavily API | Financial content search + full-page extraction | `infra/services/tavily_service.py` |
| Web Scraping | BrightData Web Unlocker | Paywalled and JS-rendered content extraction | `infra/services/brightdata_service.py` |
| YouTube Transcripts | BrightData YouTube API | Crypto analyst video transcript extraction | `infra/services/brightdata_youtube_service.py` |
| LLM — Report Writing | OpenAI gpt-5-mini | Sentiment scoring + institutional report generation | `infra/llm/openai_service.py` |
| LLM — News | Perplexity sonar | Real-time web-grounded news summarization | `infra/llm/perplexity_service.py` |
| LLM — Simulation | OpenAI gpt-5-mini | Personality decisions, scenario generation, strategic analysis | `ai/services/simulation/` |
| LLM — Fast Inference | Groq llama-3.3-70b | Low-latency LLM fallback option | `infra/llm/groq_service.py` |
| Vector Search | pgvector (Supabase) | Semantic document/news retrieval | `infra/db/vector_repository.py` |
| ML Prediction | XGBoost | Next-day BTC direction classification (UP/DOWN/NEUTRAL) | `ai/ml/trainer.py` |
| Multi-Source News | NewspaperAgent | 6 parallel search tools for cross-source reliability | `ai/agents/newspaper_agent.py` |
| Market Simulation | FinancialSimulationChain | 6-agent behavioral sim + game theory + market maker | `ai/chains/financial_simulation_chain.py` |

---

## Key File Map

```
juve/
├── ai/
│   ├── agents/
│   │   ├── price_agent.py              # IFinancialDataProvider → DailyPrice[]
│   │   ├── news_agent.py               # Perplexity news fetch + cache
│   │   ├── sentiment_agent.py          # OpenAI sentiment scoring
│   │   ├── report_agent.py             # Report orchestrator
│   │   ├── newspaper_agent.py          # Multi-source parallel search (6 tools)
│   │   └── simulation/
│   │       ├── financial_personality_agent.py   # 1 LLM call per type → PersonalityDecision
│   │       ├── population_simulation_agent.py   # 6x parallel, pure math aggregation
│   │       ├── scenario_generator_agent.py      # → OracleScenarioSet (3-5 scenarios)
│   │       ├── game_theorist_agent.py           # → GameTheoryEvaluation (trap detection)
│   │       ├── market_maker_agent.py            # → MarketMakerDecision
│   │       └── simulation_report_agent.py       # Weighted vote → SimulationResult
│   ├── chains/
│   │   ├── crypto_analysis_chain.py      # prices → news → sentiment → ML
│   │   ├── daily_report_chain.py         # analysis + report + optional simulation
│   │   └── financial_simulation_chain.py # orchestrates 5-step simulation pipeline
│   ├── config/
│   │   ├── ai_settings.py               # LLM service configurations
│   │   └── simulation_config.py         # DEFAULT_PERSONALITY_PROFILES (6 types)
│   ├── ml/
│   │   ├── feature_engineering.py       # 10-feature matrix builder
│   │   └── trainer.py                   # XGBoost train + predict
│   ├── prompts/
│   │   ├── crypto/                      # report, news, sentiment prompts
│   │   └── simulation/
│   │       ├── personality_prompts.py   # 6 system prompts + build_personality_prompt()
│   │       ├── scenario_prompt.py       # build_scenario_prompt()
│   │       ├── game_theory_prompt.py    # build_game_theory_prompt()
│   │       ├── market_maker_prompt.py   # build_market_maker_prompt()
│   │       └── population_summary.py    # crowd summary lines shared by MM + GT
│   ├── schemas/simulation/
│   │   ├── simulation_context.py        # SimulationContext (+ ContextMarketStats)
│   │   ├── personality.py               # FinancialPersonalityType, PersonalityDecision
│   │   ├── population.py                # MarketPressureResult (+ herding)
│   │   ├── scenario.py                  # OracleScenarioSet, FutureScenario
│   │   ├── game_theory.py               # GameTheoryEvaluation, TrapType
│   │   ├── market_maker.py              # MarketMakerDecision
│   │   └── simulation_result.py         # SimulationResult (final output)
│   └── services/
│       ├── reporting/
│       │   ├── report_research_service.py
│       │   └── report_writer_llm_service.py
│       └── simulation/
│           ├── personality_decision_service.py
│           ├── scenario_generator_service.py
│           ├── game_theory_service.py
│           └── market_maker_service.py
│
├── core/
│   ├── domain/
│   │   ├── entities.py                  # DailyPrice, NewsItem, DailySentiment
│   │   └── reporting.py                 # Report domain models + SimulationResult ref
│   ├── interfaces/
│   │   └── financial_data_provider.py   # OHLCVBar, IFinancialDataProvider (ABC)
│   └── config/settings.py               # App settings (env vars + price_provider_order)
│
├── infra/
│   ├── db/
│   │   ├── repositories.py              # Price/News/Sentiment/Simulation repos
│   │   ├── vector_repository.py         # pgvector semantic search
│   │   └── uow.py                       # Unit of Work pattern
│   ├── llm/
│   │   ├── openai_service.py            # OpenAI adapter (chat, search, tools)
│   │   ├── perplexity_service.py        # Perplexity adapter
│   │   └── groq_service.py              # Groq adapter
│   ├── reporting/
│   │   ├── chart_builder.py             # 5 matplotlib charts
│   │   ├── markdown_renderer.py         # report.md generation
│   │   └── pdf_renderer.py              # report.pdf (reportlab, navy theme)
│   └── services/
│       ├── providers/
│       │   ├── binance_provider.py      # IFinancialDataProvider — Binance
│       │   ├── yfinance_provider.py     # IFinancialDataProvider — yfinance (no key)
│       │   ├── ccxt_provider.py         # IFinancialDataProvider — CCXT
│       │   ├── fallback_provider.py     # Tries providers in order
│       │   └── factory.py              # create_price_provider(settings)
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
│       ├── price_volume.png             # Price + SMA7/20 + Bollinger Bands
│       ├── sentiment_trend.png          # All 5 sentiment buckets
│       ├── feature_importance.png       # XGBoost feature importance
│       ├── rsi_indicator.png            # RSI(14) momentum
│       └── scenario_outlook.png         # Bull/Base/Bear probability chart
│
├── main.py                              # CLI entry point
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

### Generate Report with Market Simulation

Add `--simulate` to append a full behavioral simulation to the report:

```bash
python main.py report --symbol BTCUSDT --date 2026-03-11 --simulate
```

The report output will include a `SIMULATION RESULT` section showing:
- Short/medium-term bias from the weighted agent vote
- Buy/sell/hold pressure percentages and dominant emotion
- Trap type detection (bull trap / bear trap / none)
- Market maker strategy and liquidity hunt zones
- Risk warning and invalidation condition

### Run Standalone Market Simulation

Run the simulation without generating a full report (faster, no PDF):

```bash
python main.py simulation --symbol BTCUSDT --date 2026-03-11 --lookback-days 30
```

Output: full `SimulationResult` printed to terminal — bias, pressure, scenarios, game theory,
market maker — and **appended to the `simulation_runs` table**, which prints its `run_id`.

That table is an **append-only log**: the primary key is a per-run UUID and `(symbol, date)` is a
non-unique index, so re-running a day adds a row rather than overwriting the earlier verdict. LLM
output is stochastic, and a track record whose history can be rewritten is not a track record. Each
row carries the extracted scalars (bias, pressure, herding, the echoed XGBoost prediction) plus the
complete `SimulationResult` as JSONB, so a stored run can be replayed in full.
Run `python -m alembic upgrade head` once to create it.
Design notes: [docs/plans/004-simulation-persistence.md](docs/plans/004-simulation-persistence.md).

### Market Statistics (Stylized Facts)

Statistical fingerprint of a symbol — fat tails, volatility clustering, tail indices —
comparing a recent window against full history. **Zero LLM calls, zero cost.**

```bash
python main.py metrics --symbol BTCUSDT --window 90 --full-window 365
python main.py metrics --symbol BTCUSDT --provider-order yfinance,ccxt_kraken   # no API key
python main.py metrics --symbol BTCUSDT --source db --json-out metrics.json
```

Output: `excess_kurtosis`, `|r|` autocorrelation at lags 1/5/10/20, left and right
Hill tail indices, RSI, and the drift distance between the two windows. Real BTC over
365 days scores excess kurtosis ≈ 6.9, `acf_abs_1` ≈ 0.20, Hill right 4.25 / left 3.18
— crashes are heavier than pumps.

The same `stylized_facts_distance()` becomes the realism score of the numeric
population engine (M2) and the fitness function of the genetic calibrator (M3).
Design notes: [docs/plans/001-stylized-facts-foundation.md](docs/plans/001-stylized-facts-foundation.md).

The simulation reads the same module: every run now carries a real RSI(14), the window's
realized volatility and excess kurtosis (`vol_regime`: low / normal / high), and **herding
measured two ways** — by archetype headcount and weighted by capital. When those two point
opposite ways, the crowd and the capital are on opposite sides, which is what the market-maker
and game-theory agents treat as a trap setup.
Design notes: [docs/plans/003-context-enrichment.md](docs/plans/003-context-enrichment.md).

### Track Record

Scores stored simulation runs against what the market actually did. Reads persisted rows only —
**zero LLM calls, zero cost.**

```bash
python main.py evaluate --symbol BTCUSDT --horizon 1
python main.py evaluate --symbol BTCUSDT --all-runs --window 90
python main.py evaluate --symbol BTCUSDT --json-out track_record.json
```

Output: hit rate, directional hit rate (realized-NEUTRAL days excluded, so a flat market can't
flatter a permanently-neutral forecaster), per-bias breakdown, calibration buckets, and a per-day
audit trail — next to **three baselines scored on the identical set of days**: XGBoost (the
prediction echoed onto each row when the run was made), always-UP, and persistence.

A hit rate on its own is marketing; the baselines are what make it information. Three policies keep
the number honest:

- **Engine segmentation** — only the newest `engine_version` is scored by default, because prompt
  changes make earlier runs incomparable (`--engine` pins one, `--all-engines` mixes with a warning).
- **One run per day** — the log is append-only and same-day runs genuinely disagree, so the latest
  run counts and the rest are reported as superseded (`--all-runs` overrides).
- **A sample-size caveat below 30 evaluated days**, printed in the output itself.

Design notes: [docs/plans/005-track-record-evaluator.md](docs/plans/005-track-record-evaluator.md).

### Daily Scheduled Runs

The evaluator can only score days that were actually run, so the track record grows with the
calendar. `scripts/daily_run.py` runs the simulation once per symbol per day and appends it to the
log — roughly **11 mini-class LLM calls, ~$0.035 per symbol per day** (~$1/month for one symbol).

```bash
python scripts/daily_run.py --dry-run                              # cost estimate, spends nothing
python scripts/daily_run.py --symbols BTCUSDT --skip-if-exists     # the scheduled invocation
python scripts/daily_run.py --symbols BTCUSDT,ETHUSDT              # multi-symbol
python scripts/daily_run.py --help                                 # Task Scheduler registration
```

It isolates per-symbol failures, and re-reads the row afterwards to catch the case where the chain
succeeds but `persist_simulation_result` swallows a write error. `--skip-if-exists` is the
double-spend guard: `simulation_runs` is append-only, so an unattended retry costs money and adds a
duplicate rather than overwriting.

**Backfilling old dates is deliberately not supported.** `build_news_user_prompt` sends only
`{target_date, asset}` to Perplexity with no published-before filter, so researching a past date
returns articles written *after* it. That hindsight would leak into the sentiment feature and
inflate the very hit rate this project exists to report honestly. Score days forward only.

### Numeric Population Engine (M2)

A pure-numpy market simulator under `ai/engine/` — six archetype cohorts of representative agents
with Pareto-distributed capital (α ≈ 1.2) move through a shared 6-state behavioral machine
(watching → accumulating → fomo-buying → holding → exiting → panic-selling); their capital-weighted
excess demand drives an asymmetric price-impact update (crashes steeper than rallies). Fully
seeded and deterministic, ~100 ms per 400-step run. **Zero LLM calls, zero cost.**

```bash
python main.py engine-realism --symbol BTCUSDT --replications 10 --seed 42
python main.py engine-realism --symbol BTCUSDT --steps 400 --json-out engine.json
```

The report scores the engine's simulated returns against real closes with the same
`stylized_facts_distance()` used by `metrics` — and prints the M2 exit criterion verdict
(excess kurtosis > 0, positive `|r|`-autocorrelation at lags 1–20) honestly. With the
realism-tuned default parameters it reads **MET** (kurtosis +0.86, all four abs-ACF lags
positive, verified on four independent seed sets); the report still names the largest gap
contributors — kurtosis magnitude and short-lag ACF overshoot — which are the M3 GA's targets.
The 29 bounded genes in `ai/engine/parameters.py` (`GENE_SPECS`)
are the chromosome the M3 genetic calibrator searches (see **GA Calibration** below).
Design notes: [docs/plans/006-population-engine.md](docs/plans/006-population-engine.md).

The engine stays blind to the news on purpose — the **daily parameter mapper** conditions it:

```bash
python main.py engine-map --symbol BTCUSDT
python main.py engine-map --symbol BTCUSDT --signals "{\"crowd_excitement\": 0.8, \"news_shock\": 0.6}"
```

One cheap LLM call reads today's context (sentiment, momentum, headlines, regime) into four
bounded behavioral signals — crowd excitement, directional bias, news shock, uncertainty — and a
pure deterministic mapping tilts the tuned parameters, clipped to the gene bounds. Neutral
signals reproduce the defaults exactly, any LLM failure falls back to them, and `--signals`
bypasses the LLM entirely ($0). The report prints the signals, the rationale, the genes that
moved, and the mapped-vs-default-vs-real statistics side by side.
Design notes: [docs/plans/007-llm-parameter-mapper.md](docs/plans/007-llm-parameter-mapper.md).

### GA Calibration (M3)

A pure-numpy genetic algorithm searches the full 29-gene θ space against real closes —
fitness is the same `stylized_facts_distance`, minimized over 10 fixed-seed replications per
candidate (common random numbers, so fitness is deterministic and cacheable). Tournament
selection (k=2), uniform crossover (0.7), bounds-scaled gaussian mutation (0.05), elitism (2),
and a warm start from the tuned default. A **walk-forward gate** then re-scores the winner
against the default on the most recent 150 closes — a window and seed set the GA never saw.
**Zero LLM calls, zero cost.**

```bash
python main.py engine-calibrate --symbol BTCUSDT
python main.py engine-realism --symbol BTCUSDT --params-file outputs/calibration/<run>/theta.json
```

Each run streams `outputs/calibration/<run>/generations.jsonl` while it converges (the app's
GA Calibration page watches it live) and finishes with `theta.json` (the calibrated θ, loadable
via `--params-file`) and `result.json` (config, gene deltas, walk-forward report, and the M3
exit-criterion verdict — **MET or NOT MET, published either way**). The tuned defaults in
`EngineParams` stay pinned: a calibrated θ is an explicit artifact, adopted deliberately.
Design notes: [docs/plans/009-ga-calibration.md](docs/plans/009-ga-calibration.md).

### Streamlit App (demo / validation surface)

```bash
venv/Scripts/python.exe -m streamlit run app/Home.py
```

Seven pages on a dark navy institutional theme. **Browsing costs $0** — spending requires an
explicit confirm-gated click, and only two pages have one:

| Page | What it shows |
| :-- | :-- |
| **Home** | Latest verdict card, herding gauge, quick stats, simulation-vs-XGBoost agreement |
| **Simulation Dashboard** | One run fully unpacked: pressure donut, 6 personality cards, herding, market-maker and game-theorist panels, scenarios, invalidation conditions |
| **Track Record** | `TrackRecordReport` rendered honest: provenance/exclusions first, baselines on the identical day set, calibration, candles with ✓/✗ verdicts, and the 30-day caveat |
| **Market Metrics** | Stylized facts recent-vs-full, fat-tail histogram, regime drift ($0, zero LLM) |
| **Run Simulation** | Runs the full LLM simulation chain and persists it (~$0.035, confirm-gated). Today only — backdating is refused for the same hindsight reason as `daily_run.py` |
| **Population Engine** | The plan-008 playground: $0 sandbox where signal + θ sliders drive the pure-numpy engine live (price paths, crowd-state evolution, herding, realism vs real closes); one confirm-gated ~$0.005 click maps today's context onto the sliders. Fully ephemeral — nothing persisted |
| **GA Calibration** | The plan-009 dashboard: $0 reader over `outputs/calibration/` — live convergence while a CLI run streams, walk-forward verdict badge, calibrated-vs-default fitness on both windows, per-metric contribution bars, gene deltas, copyable calibrated θ. Launches nothing (calibrations are CLI-only) |

The app layer (`app/`) imports `ai`/`infra`/`core`; nothing imports it back.

### Running Without a Binance API Key

Every provider except Binance works unauthenticated:

```bash
PRICE_PROVIDER_ORDER=yfinance,ccxt_kraken python main.py metrics --symbol BTCUSDT
```

Measured over 425 BTCUSDT daily bars, the stylized facts are effectively identical
across `binance`, `yfinance`, `ccxt_kraken` and `ccxt_binance` (fingerprint distance
≤ 0.001, versus 0.6–0.7 for a genuine change of market regime). The only feature
lost is Binance's taker buy/sell split, which `PriceAgent` neutralises to
`buy_sell_ratio = 1.0`.

### Default Parameters

| Parameter | Default | Setting |
| :--- | :--- | :--- |
| `--symbol` | `BTCUSDT` | `settings.default_symbol` |
| `--lookback-days` | `30` | `settings.report_default_lookback_days` |
| `--formats` | `md,pdf` | — |
| `--max-sources` | `8` | `settings.report_max_sources` |
| `--simulate` | `false` | flag — no default |
| `--window` (metrics) | `90` | `DEFAULT_RECENT_WINDOW_DAYS` |
| `--full-window` (metrics) | `365` | `DEFAULT_FULL_WINDOW_DAYS` |
| `--source` (metrics) | `provider` | `provider` \| `db` |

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
| Personality agents (×6) | `gpt-5-mini` (JSON mode) | OpenAI |
| Scenario generator | `gpt-5-mini` (JSON mode) | OpenAI |
| Game theorist | `gpt-5-mini` (JSON mode) | OpenAI |
| Market maker | `gpt-5-mini` (JSON mode) | OpenAI |
| Population aggregator | No LLM — pure math | Local |
| Simulation report | No LLM — weighted vote | Local |

---

## Measured Results — and Why the Prediction Layer Failed

Everything above describes what was **built**. This section describes what it **did**, measured
against real BTC closes. Full audit with methodology: [`docs/notes/2026-08-14-reality-audit.md`](docs/notes/2026-08-14-reality-audit.md).

**Window:** 2026-07-13 → 2026-08-13 · 31 LLM-chain runs, 19 numeric-engine runs, ±1% direction band.
Every verdict was written to an append-only log *before* its outcome existed — no backfill, no hindsight.

### The market being predicted

32 days · mean daily return **+0.028%** · daily σ 1.34% · **59% of days closed inside ±1%** ·
total move over the window **+0.62%**. A flat, range-bound month — the hardest regime for a
directional system, and one where "always NEUTRAL" is a very strong strategy.

### Directional accuracy

| Predictor | Short bias @ 1 day (n=30) | Medium bias @ 7 days (n=24) |
| :--- | :--- | :--- |
| **The simulation** | **23.3%** | **16.7%** |
| always-NEUTRAL | **56.7%** | 25.0% |
| XGBoost (the throwaway baseline) | 36.7% | 29.2% |
| persistence | 33.3% | 25.0% |
| always-UP | 20.0% | 37.5% |

The simulation finished **last against every baseline, at both horizons, in both prompt versions**
(`phase3a-ws4` 11.1%, `phase3c-newspaper` 41.7% — the latter only because 75% of its days were
neutral; against its own contemporaneous baselines it still lost).

**The numeric engine's 61.1% is not a result.** It emitted `NEUTRAL` on all 18 scored days — a
constant, matching the always-NEUTRAL baseline exactly. Its medium-term output was the opposite
constant (`BULLISH` ×12) and scored **0/12**.

### Do the behavioural aggregates carry information?

21 correlation tests (7 signals × 3 horizons) against forward returns. **None significant**; best
p = 0.092, where pure noise across 21 tests would be expected to produce a minimum p ≈ 0.05.

| Signal | r @ 1d | r @ 7d |
| :--- | :--- | :--- |
| `weighted_capital_flow` | −0.099 | −0.211 |
| `total_buy_pressure` | +0.060 | +0.037 |
| `herding_direction` | −0.090 | −0.217 |
| `capital_weighted_herding` | −0.131 | −0.214 |

Capital flow and both herding gauges carry the **wrong sign**. The conceptual core of the product —
capital-weighted pressure and crowd-vs-capital divergence — has no measurable relationship with what
the market subsequently did.

### Game theory and confidence

- **Trap calls:** 1 of 8 high-conviction calls (p ≥ 0.60) resolved in the called direction. Bull traps
  were followed by a *positive* mean return, bear traps by a *negative* one — backwards on average.
- **Confidence is inverted:** every call made above 0.2 confidence was wrong — **0 for 16**. If true
  accuracy were even 33%, P(0/16) ≈ 0.0015. Low-confidence calls scored 50% only because they are
  NEUTRAL calls in a mostly-neutral market.

### Why it failed — three diagnosed causes

**1. Two of six agents are constants, including the heaviest one.**
Across 31 runs with zero fallbacks:

| Archetype | Action distribution |
| :--- | :--- |
| `methodical_investor` | **HOLD 100%** |
| `whale_accumulator` | **HOLD 97%** · BUY 3% |
| `panic_seller` | SELL 65% · HOLD 35% |
| `cautious_investor` | HOLD 58% · SELL 42% |
| `fomo_trader` | HOLD 45% · BUY 39% · SELL 16% |
| `speculator` | HOLD 61% · BUY 26% · SELL 13% |

Since `market_impact = capital_share × confidence`, the Whale carries **35% of all price
impact** — and it has moved once in the project's entire history. The single largest weight in
the pressure aggregate contributes almost no variance, which structurally explains the
zero correlations above. This is an architecture defect, not a sample-size artifact.

**2. The system manufactures conviction from a flat tape.**
Ask six LLM agents "what would you do?" and they always produce an opinion; the weighted vote
converts those opinions into a directional verdict. There is no mechanism with real probability
mass that outputs "nothing is happening today." The system issued 16 directional calls in a month
containing 13 directional days, distributed nearly independently of which days those were.
More data does not fix this; only a redesign does.

**3. The realism criterion was a sign test, so it passed while badly missing the magnitude.**
The M2 exit criterion (excess kurtosis > 0, abs-ACF > 0) was met at **+0.86 against real BTC's
+6.8** — an eighth of the target — while a third stylized fact was violated in the opposite
direction: `acf_return_1 = +0.41` against a real value of ≈0, meaning the simulated market has
strongly predictable direction, which real markets do not. Passing on sign while failing on
magnitude let a partially-working engine be recorded as MET.

### What the GA contributed

One real calibration run, verdict **NOT MET** (in-sample 2.9× better, out-of-sample 2.0× worse —
textbook overfitting, correctly caught by the walk-forward gate). It produced exactly one durable
finding: `imitation_strength` ranged 0.007 ↔ 0.76 across runs, i.e. **several parameters are not
identifiable from stylized facts alone**. That finding required no further runs and is the most
transferable thing the GA produced.

### What actually worked

The **measurement apparatus** — and it is the reason this section can exist:

- **Append-only verdict log** (UUID PK, deliberately non-unique date index) — no published verdict
  was ever rewritten, so the record could be audited after the fact.
- **No-backfill rule** — news is fetched without a published-before filter, so backdating would leak
  hindsight. Every number above is genuinely out-of-sample.
- **Nullable statistics** — a metric with an insufficient window returns `None`, never `0.0`, so
  "unmeasured" is distinguishable from "zero."
- **Report-never-assert** — exit criteria live in CLI reports, not in tests, so an honest NOT MET
  could not be silenced by editing a test.

Those four decisions let an outside audit falsify the product's central claim in one afternoon,
using the project's own data. Most systems in this category structurally cannot be audited this way.

### Transferable lessons

1. **Test the null before building the system.** "Always NEUTRAL" scores 57% in this market — five
   lines of code and $0 on day one. Knowing the bar is 57% rather than 33% reframes the entire
   product thesis before 178 modules exist.
2. **LLMs always have an opinion.** Any architecture that asks a model "what would you do?" and
   aggregates will manufacture conviction from noise. The "no signal" branch needs real mass and
   must be tested explicitly.
3. **Validate intermediate layers, not just final output.** A five-line query on day three would
   have caught the Methodical Investor's 100%-HOLD constancy. Instead it ran for a month, weighted
   at 30% of capital.
4. **Complexity is not information.** Nine LLM calls, 384 agents, 29 genes, six archetypes — and
   r ≈ 0.1 against reality. The simplest component in the system (XGBoost, 9 features) is the most
   accurate one in it.
5. **Build the scoreboard before the model.** Persisting verdicts append-only before there was
   anything worth persisting is why the truth arrived in 25 days instead of after two years of
   narrative.
6. **Small samples can't support a good number or a bad one — but they do support structural
   findings.** The 23.3% hit rate is noisy. "The whale never moves" and "0 for 16 confident calls"
   are not.
7. **Pre-register magnitudes, not just signs.** A criterion that only checks direction will pass a
   model that is off by 8×.

### Status

The prediction product is not viable on this evidence and no accuracy claim should be made from
this repository. What stands is the architecture, the instrumentation, and a measured negative
result — published in full, including the parts that are unflattering.

---

*For informational purposes only. Not financial advice.*
