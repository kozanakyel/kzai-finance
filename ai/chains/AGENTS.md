# AI Chains Guide

## Scope
Top-level pipeline composers that orchestrate agents and services in order.
- `crypto_analysis_chain.py` — `run_crypto_analysis_chain(...)`: PriceAgent → NewsAgent → SentimentAgent → FeatureEngineer → ModelTrainer; returns a dict (prices, news, sentiments, features, prediction, warnings).
- `daily_report_chain.py` — `run_daily_report_chain(...)`: runs the analysis chain then `ReportAgent.create_report()`. It also accepts a `simulate` flag (plus injectable `report_agent` / `analysis_runner`); when `simulate=True` it runs the Phase-2 simulation and attaches the result to the report. Check the current signature in code rather than memorizing it.
- `financial_simulation_chain.py` — `FinancialSimulationChain` (the one class-based chain, since it holds agent instances); also exposes `build_simulation_context(snapshot)`. See `ai/agents/simulation/AGENTS.md` for ordering.

## Rules
1. **Function-based chains stay functions** — do not add class wrappers. (`FinancialSimulationChain` is class-based only because it caches agent instances.)
2. **Always accept a shared `store: IDataStore`** and pass the same instance from `main.py` or tests, so the pipeline uses one DB session, not many.
3. **Never hold a DB session open during an LLM call** — chains close all UoW contexts before ML / research / writing steps.
4. **Prediction failures are non-fatal** — caught, appended to `warnings`, and a zero-confidence NEUTRAL `PredictionResult` is returned.
5. **Chains never upsert directly** — agents own all DB writes.
