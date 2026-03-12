# AI Agents Guide

## Scope
Cache-first orchestrators. Each agent checks the DB for existing records, fetches only missing dates from external sources, then upserts results. Agents never raise — they catch exceptions, log warnings, and return fallback values.

## Files

### `price_agent.py` — PriceAgent
- `fetch_and_process(days, symbol, end_date)` → `list[DailyPrice]`
- Checks DB for full `days` count; if short, calls `BinanceService` (sync, via `asyncio.to_thread()`) for hourly klines
- Aggregates hourly → daily OHLCV + buy/sell ratio + volatility + price_change_pct
- Upserts all new rows; returns merged cached + fetched prices sorted by date

### `news_agent.py` — NewsAgent
- `fetch_news_range(end_date, days, asset, symbol)` → `list[NewsItem]`
- Fetches DB for date range; concurrently gathers missing dates via `NewsLLMService` (Perplexity)
- Falls back to placeholder `NewsItem(content="No news available.")` on LLM error per date

### `sentiment_agent.py` — SentimentAgent
- `analyze_all(news_list, symbol)` → `list[DailySentiment]`
- Checks DB for existing sentiment per date; calls `SentimentLLMService` (OpenAI JSON) for missing items
- Falls back to zero-score `DailySentiment` if LLM fails

### `report_agent.py` — ReportAgent
- `create_report(request, analysis_result)` → `DailyFinancialReport`
- Calls `ReportResearchService` → `EvidenceBundle`
- Calls `ReportWriterLLMService` → `DailyReportResponse` (falls back to `_fallback_sections()` on error)
- Builds risk matrix + scenarios (LLM output or deterministic fallback)
- Builds citations from evidence (LLM or top-5 fallback)
- Calls `ChartBuilder`, `MarkdownRenderer`, `PdfRenderer`, writes `manifest.json`
- Static `build_market_snapshot(request, analysis_result)` can be called without a full agent instance

## Rules
1. All agents accept optional injected services at construction (dependency injection for tests); defaults wire to real services.
2. Cache hit = DB record count matches requested `days`; any shortfall triggers full missing-date fetch.
3. Never raise from an agent — always return a valid fallback domain object.
4. `ReportAgent` is the only agent that calls `infra/reporting/`; PriceAgent, NewsAgent, SentimentAgent are pure data agents.
5. `manifest.json` is written by `ReportAgent._write_manifest()`, not by renderers.
