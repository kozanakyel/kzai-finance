# AI Layer Guide

## Scope
Orchestration agents, workflow chains, LLM-backed services, ML pipeline, prompts, and structured output schemas. May import from both `core/` and `infra/`.

## Subdirectories
- `agents/` — 4 cache-first orchestrators: PriceAgent, NewsAgent, SentimentAgent, ReportAgent
- `chains/` — 2 async pipeline functions: `crypto_analysis_chain`, `daily_report_chain`
- `services/crypto/` — LLM wrappers for news (Perplexity), sentiment (OpenAI JSON), and newspaper query generation; all use `execute(prompt: str)`
- `services/reporting/` — research aggregator, report writer, and translation services; all use `execute(prompt: str)`
- `ml/` — in-memory XGBoost pipeline: FeatureEngineer + ModelTrainer
- `prompts/` — pure string builders (no I/O) for all LLM system/user prompts; builders return `json.dumps({...}, ensure_ascii=False)`
- `schemas/` — Pydantic output schemas for LLM JSON responses
- `config/ai_settings.py` — `AI_SETTINGS` singleton with 3 `LLMModelServiceConfig` entries
- `utils/fallback_decorators.py` — `with_llm_fallback` decorator for provider retry

## Key Rules
1. **Cache-first.** Agents check DB before calling any external API; only missing dates trigger fetches.
2. **Never hold a DB session during an LLM call.** Close UoW context before any `await` on an LLM service.
3. **`AI_SETTINGS` singleton.** Never hardcode model names — use `AI_SETTINGS.NEWS_SERVICE_CONFIG`, `SENTIMENT_SERVICE_CONFIG`, `REPORT_WRITER_CONFIG`.
4. **Agents never raise.** Catch all exceptions, log warnings, return fallback values.
5. Prompts live in `ai/prompts/` only — never inline strings in service or agent files. System prompts include a `JSON INPUT SCHEMA` section. Builder functions return `json.dumps({...}, ensure_ascii=False)`.
6. All services in `ai/services/` expose a single `execute(prompt: str)` method. The `prompt` is always `json.dumps({...}, ensure_ascii=False)`. The `execute()` docstring defines the expected JSON input schema.
7. `ensure_ascii=False` is mandatory for all `json.dumps()` calls that produce LLM prompts or payloads.
8. Chains are function-based (not class-based); always accept a shared `store: IDataStore` argument.
9. ML pipeline is stateless — trained fresh each run, no model persistence to disk.

## Configuration
```python
from ai.config.ai_settings import AI_SETTINGS

# Available configs
AI_SETTINGS.NEWS_SERVICE_CONFIG       # Perplexity Sonar, 6k tokens
AI_SETTINGS.SENTIMENT_SERVICE_CONFIG  # OpenAI gpt-4o-mini, JSON mode, 24k tokens
AI_SETTINGS.REPORT_WRITER_CONFIG      # OpenAI gpt-4o-mini, JSON mode, 24k tokens
```
