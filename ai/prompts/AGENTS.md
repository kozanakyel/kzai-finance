# AI Prompts Guide

## Scope
All LLM prompt templates for every pipeline (crypto analysis, reporting, simulation). Pure string constants and builder functions — no I/O, no imports from `infra/`. This is the *only* place prompt strings may live (see root rule 8).

## Cross-Prompt Rules
1. **System prompts are module-level constants; user prompts are builder functions.** Builders return `json.dumps({...}, ensure_ascii=False)`. Do not mix the two patterns or inline data into a system-prompt constant.
2. **System prompts must contain a `JSON INPUT SCHEMA` section** documenting the shape of the user-prompt JSON, so the paired service can rely on field names.
3. **Prompts that expect JSON output must instruct JSON-only output** matching the corresponding schema. Prompts that expect prose (e.g. macro research) must not — do not add `response_format` for those service calls.
4. Update prompts here only; services pick them up via `AI_SETTINGS`. Never inline a prompt string in a service or agent.

## Crypto Analysis Prompts
- The sentiment prompt scores five float fields (`politics_score`, `fed_score`, `trader_score`, `bitcoin_score`, `overall_score`) plus `explanation`, in range `-1.0..+1.0`. Adding few-shot examples here to recalibrate is safe and encouraged.
- `FEATURE_LABELS` **must stay in sync with `ModelTrainer.FEATURE_NAMES`** — same keys, or the report's feature labels drift from the model.

## Reporting Prompts
- The translation prompt sends and receives **valid JSON** — never use it as a plain-text completion.
- **Never translate:** JSON keys, URLs, tickers (BTC/ETH/PAXG), numbers, probabilities, proper nouns, or standardized labels (HIGH/MED/LOW, Bull/Base/Bear). Only descriptive narrative text is translated.

## Simulation Prompts
- **System prompts are templates, not data containers.** Market/price data belongs in the user message (the `context_json` argument to the builder), never baked into a system-prompt constant.
- **Personality prompts must reference `action`, `confidence`, `capital_flow_score`, and `reasoning` by name** — `PersonalityDecisionService` parses these fields by name.
- **Game-theory and market-maker prompts must instruct a non-empty `disclaimer` field** with the fixed text `"Simulated analysis only. Not financial advice."`.
- `PERSONALITY_SYSTEM_PROMPTS` is keyed by `FinancialPersonalityType.value` — one entry per personality type.
- `build_*_prompt(context_json: str) -> str` accepts a JSON-serialized `SimulationContext` and returns the user message.
