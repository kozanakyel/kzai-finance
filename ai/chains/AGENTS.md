# AI Chains Guide

## Scope
Top-level pipeline composers. Function-based async workflows that orchestrate agents and services in order.

## Files

### `crypto_analysis_chain.py`
**`run_crypto_analysis_chain(symbol, days, end_date, store)`** → `dict`

Pipeline order: PriceAgent → NewsAgent → SentimentAgent → FeatureEngineer → ModelTrainer

Returns dict with keys:
- `prices` — `list[DailyPrice]`
- `news` — `list[NewsItem]`
- `sentiments` — `list[DailySentiment]`
- `features` — `list[DailyFeatures]`
- `prediction` — `PredictionResult` (zero-confidence NEUTRAL on failure)
- `warnings` — `list[str]` (non-fatal issues collected throughout)

### `daily_report_chain.py`
**`run_daily_report_chain(request, store)`** → `DailyFinancialReport`

Pipeline: `run_crypto_analysis_chain()` → `ReportAgent.create_report()`

## Rules
1. Chains are pure async functions — do not add class wrappers.
2. Always accept a shared `store: IDataStore`; pass the same instance from `main.py` or tests to avoid multiple DB sessions.
3. **Never hold a DB session open during an LLM call.** The analysis chain closes all UoW contexts before the ML step; report chain closes them before research/writing steps.
4. Prediction failures are non-fatal: exceptions are caught, appended to `warnings`, and return `PredictionResult(confidence=0.0, direction=NEUTRAL)`.
5. Chains do not upsert directly — agents handle all DB writes internally.
