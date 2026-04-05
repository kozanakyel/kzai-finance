# Repo Guide

## Purpose
- `core/` - domain models, interfaces, enums, exceptions, settings. No external deps.
- `infra/` - DB persistence, LLM adapters, external APIs (Binance/Tavily/BrightData), report renderers.
- `ai/` - agents (orchestrators), chains (pipelines), LLM services, ML pipeline, prompts.
- `tests/` - async pytest coverage with real data.
- `plan/` - implementation plans and architecture notes.

## Layer Dependency Direction
```text
ai/  ->  core/ + infra/
infra/  ->  core/ only
core/  ->  nothing (no cross-layer imports)
```

## Full Pipeline
```text
Binance -> PriceAgent -> DB cache
Perplexity -> NewsAgent -> DB cache
OpenAI JSON -> SentimentAgent -> DB cache
FeatureEngineer (10 features) -> XGBoost -> PredictionResult
OpenAI/Tavily/BrightData/Perplexity -> ReportResearchService -> EvidenceBundle
OpenAI JSON -> ReportWriterLLMService -> DailyReportResponse
ChartBuilder + MarkdownRenderer + PdfRenderer -> outputs/reports/{SYMBOL}/{DATE}/
```

## Run Commands
```bash
# Analysis pipeline only
venv/Scripts/python.exe main.py analysis --symbol BTCUSDT --days 30

# Full report (analysis + report generation)
venv/Scripts/python.exe main.py report --symbol BTCUSDT --language tr
```

## Cross-Cutting Rules
1. **Never hold a DB session open during an LLM call.** Close UoW context first, then call LLM.
2. **Binance is sync.** Always wrap `BinanceService` calls in `asyncio.to_thread()`.
3. **Cache-first.** Agents check DB before calling external APIs. Missing dates only trigger fetches.
4. **`AI_SETTINGS` singleton.** Never hardcode model names - use `AI_SETTINGS.*_CONFIG` in services.
5. **Upsert only.** All DB writes use `ON CONFLICT DO UPDATE`; never plain `INSERT`.
6. **Agents never raise.** Catch all exceptions, log warnings, return fallback values.
7. **Use Pydantic for schemas.** Response models, DTOs, and structured payload contracts must be `BaseModel` classes, not dataclasses.
8. **Prompts in `ai/prompts/` only.** All LLM prompts — system prompts, user prompts, builder functions — live under `ai/prompts/`. Never inline prompt strings in agents or services.
9. **AI services use `execute(prompt: str)`.** Every service in `ai/services/` exposes a single `execute(prompt: str)` method. The `prompt` is always a `json.dumps({...}, ensure_ascii=False)` string. The docstring of `execute()` defines the expected JSON input schema.
10. **`ensure_ascii=False` everywhere.** All `json.dumps()` calls for LLM prompts and payloads must use `ensure_ascii=False`.

## Process
- For new report features: define domain model in `core/domain/` first, then wire services in `ai/`, render in `infra/reporting/`.
- Symbol format: always `BTCUSDT` style. Use `utils/symbols.py` for `symbol_to_asset()` conversion.
- Supabase DB URL: `postgresql://postgres.gumcnueyyxpmruwymehz:[pw]@aws-1-eu-central-1.pooler.supabase.com:5432/postgres`
