# Repo Guide

## Purpose
- `core/` - domain models, interfaces, enums, exceptions, settings. No external deps.
- `infra/` - DB persistence, LLM adapters, external APIs (Binance/yfinance/CCXT/Tavily/BrightData), report renderers, price providers.
- `ai/` - agents (orchestrators), chains (pipelines), LLM services, ML pipeline, prompts, simulation engine.
- `tests/` - async pytest coverage with real data (unit + integration + agent tests).
- `plan/` - implementation plans and architecture notes.

## Layer Dependency Direction
```text
ai/  ->  core/ + infra/
infra/  ->  core/ only
core/  ->  nothing (no cross-layer imports)
```

## Full Pipeline (Phase 1 + Phase 2)

### Phase 1: Analysis & Report
```text
IFinancialDataProvider (Binance → yfinance → CCXT fallback)
  -> PriceAgent -> DailyPrice[] -> DB cache
Perplexity -> NewsAgent -> NewsItem[] -> DB cache
OpenAI JSON -> SentimentAgent -> DailySentiment[] -> DB cache
FeatureEngineer (10 features) -> XGBoost -> PredictionResult
OpenAI/Tavily/BrightData/Perplexity -> ReportResearchService -> EvidenceBundle
OpenAI JSON -> ReportWriterLLMService -> DailyReportResponse
ChartBuilder + MarkdownRenderer + PdfRenderer -> outputs/reports/{SYMBOL}/{DATE}/
```

### Phase 2: Financial Market Simulation (optional, --simulate flag)
```text
MarketSnapshot -> build_simulation_context() -> SimulationContext
  -> ScenarioGeneratorAgent (LLM) -> OracleScenarioSet
  -> 6x FinancialPersonalityAgent (LLM, asyncio.gather) -> PersonalityDecision[]
  -> PopulationSimulationAgent (no LLM, pure math) -> MarketPressureResult
  -> MarketMakerAgent (LLM)   ─┐ asyncio.gather
  -> GameTheoristAgent (LLM)  ─┘ -> (MarketMakerDecision, GameTheoryEvaluation)
  -> SimulationReportAgent (no LLM, weighted vote 40/35/25) -> SimulationResult
  -> DailyFinancialReport.simulation_result
```

## Run Commands
```bash
# Analysis pipeline only
venv/Scripts/python.exe main.py analysis --symbol BTCUSDT --days 30

# Full report (analysis + report generation)
venv/Scripts/python.exe main.py report --symbol BTCUSDT --language tr

# Full report + simulation
venv/Scripts/python.exe main.py report --symbol BTCUSDT --simulate

# Standalone simulation (no report PDF/MD)
venv/Scripts/python.exe main.py simulation --symbol BTCUSDT --lookback-days 30
```

## Price Provider Abstraction

`PriceAgent` no longer imports `BinanceService` directly. It uses `IFinancialDataProvider`:

```
settings.price_provider_order = ["binance", "yfinance", "ccxt"]   # default
```

Override in `.env` to skip Binance in sandbox environments:
```
PRICE_PROVIDER_ORDER=yfinance,ccxt
```

Symbol mapping is automatic: `BTCUSDT` → `BTC-USD` (Yahoo) or `BTC/USDT` (CCXT).
When `buy_sell_ratio` is unavailable from a provider, `PriceAgent` defaults to `1.0` (neutral).

## Cross-Cutting Rules
1. **Never hold a DB session open during an LLM call.** Close UoW context first, then call LLM.
2. **Binance and CCXT are sync.** Always wrap their calls in `asyncio.to_thread()`.
3. **Cache-first.** Agents check DB before calling external APIs. Missing dates only trigger fetches.
4. **`AI_SETTINGS` singleton.** Never hardcode model names — use `AI_SETTINGS.*_CONFIG` in services.
5. **Upsert only.** All DB writes use `ON CONFLICT DO UPDATE`; never plain `INSERT`.
6. **Agents never raise.** Catch all exceptions, log warnings, return fallback values. Simulation agents always return a valid schema type even on total LLM failure.
7. **Use Pydantic for schemas.** Response models, DTOs, and structured payload contracts must be `BaseModel` classes, not dataclasses.
8. **Prompts in `ai/prompts/` only.** All LLM prompts — system prompts, user prompts, builder functions — live under `ai/prompts/`. Never inline prompt strings in agents or services.
9. **AI services use `execute(prompt: str)`.** Every service in `ai/services/` exposes a single `execute(prompt: str)` method. The `prompt` is always a `json.dumps({...}, ensure_ascii=False)` string. The docstring of `execute()` defines the expected JSON input schema.
10. **`ensure_ascii=False` everywhere.** All `json.dumps()` calls for LLM prompts and payloads must use `ensure_ascii=False`.
11. **`PopulationSimulationAgent` and `SimulationReportAgent` have zero LLM calls.** They are pure math/logic aggregators.
12. **`IFinancialDataProvider` contract.** All providers accept Binance-format symbols. Internal `normalize_symbol()` converts. Callers never know about provider-specific formats.

## Simulation Agent Rules (additional)
- `market_impact = population_share × capital_share × confidence` — computed by `FinancialPersonalityAgent`, not by the LLM.
- `total_buy_pressure + total_sell_pressure + total_hold_percentage ≈ 1.0` — enforced in `PopulationSimulationAgent._compute_aggregates()`.
- `disclaimer` fields in `GameTheoryEvaluation` and `MarketMakerDecision` must always be non-empty.
- `SimulationContext` is immutable (Pydantic `model_copy(update=...)` to attach scenarios).

## Process
- For new report features: define domain model in `core/domain/` first, then wire services in `ai/`, render in `infra/reporting/`.
- For new simulation agents: add schema in `ai/schemas/simulation/`, prompt in `ai/prompts/simulation/`, service in `ai/services/simulation/`, agent in `ai/agents/simulation/`.
- Symbol format: always `BTCUSDT` style. Use `utils/symbols.py` for `symbol_to_asset()` conversion.
- Supabase DB URL: `postgresql://postgres.gumcnueyyxpmruwymehz:[pw]@aws-1-eu-central-1.pooler.supabase.com:5432/postgres`

## Sub-module AGENTS.md Files
- `infra/services/providers/AGENTS.md` — price provider layer details
- `ai/agents/simulation/AGENTS.md` — simulation agents, profiles, impact formula
- `ai/services/simulation/AGENTS.md` — simulation LLM service interface rules
- `ai/schemas/simulation/AGENTS.md` — schema dependency order and invariants
- `ai/prompts/simulation/AGENTS.md` — prompt design rules, builder function contract
