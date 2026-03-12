# Core Domain Guide

## Scope
All Pydantic domain models — the single source of truth for data shapes flowing through the pipeline. No DB, no LLM, no I/O.

## Files

### Pipeline entities (`entities.py`)
- `PriceDirection` — enum: `UP / DOWN / NEUTRAL`
- `DailyPrice` — OHLCV + volume, volatility, buy_sell_ratio (symbol + date keyed)
- `NewsItem` — date + content string
- `DailySentiment` — 5 float scores (-1 to +1) + explanation + raw_news; all default to `0.0`
- `DailyFeatures` — 10-feature vector for ML; `next_day_direction` is `None` for the latest row
- `PredictionResult` — predicted direction, confidence, feature importance dict, explanation

### Report models (`reporting.py`)
- `DailyReportRequest` — CLI input: symbol, report_date, formats, output_dir, max_sources
- `MarketSnapshot` — assembled pipeline output fed into report generation
- `EvidenceItem` / `EvidenceBundle` — web research results from `ReportResearchService`
- `ReportSection` — single named section (key, title, content)
- `RiskMatrixItem` — risk, likelihood (Low/Medium/High), impact, monitoring_signal
- `ScenarioItem` — Bull/Base/Bear scenario with price_target, probability, narrative
- `CitationEntry` — URL, title, source note for report footnotes
- `ChartArtifact` — chart file path + metadata
- `DailyFinancialReport` — **final output object** wrapping all of the above + artifact paths

### Contracts (`repositories.py`, `unit_of_work.py`)
- `IPriceRepository`, `INewsRepository`, `ISentimentRepository` — async CRUD contracts
- `IDataStore` — top-level interface; infra `DataStore` implements this
- `IUnitOfWork` — context manager contract; infra `SqlAlchemyUnitOfWork` implements this

### Other (`vector_record.py`)
- `VectorRecord`, `QueryVectorRecord` — pgvector embedding store models

## Rules
1. Pure Pydantic `BaseModel` only. Never import SQLAlchemy, httpx, or any I/O library here.
2. `DailySentiment` score defaults of `0.0` are intentional (neutral fallback, not a bug).
3. `DailyFeatures.next_day_direction = None` on the most recent row — `FeatureEngineer.to_numpy()` filters it out.
4. `MarketSnapshot.price_change_from_previous_close` is a `@property` — do not store it; use it in renderers.
5. `DailyFinancialReport` is the single output contract for the entire pipeline; downstream renderers accept only this type.
6. Symbol normalization lives in `DailyReportRequest._normalize_symbol` (strips + uppercases). Don't re-normalize elsewhere.
