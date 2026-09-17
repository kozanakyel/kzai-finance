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
- **The customer narrative prompt (plan 011) forbids computing or inventing numbers.** The user prompt carries a pre-computed `facts` dict; every figure the model mentions must appear verbatim in it, null facts are acknowledged as "not available", and recommendations are monitoring guidance, never signals. It always writes English — tr/de go through the translation service afterwards. Glossary definitions and PDF chrome are static per-language dicts in `infra/reporting/customer_glossary.py`, never LLM output.

## Simulation Prompts
- **System prompts are templates, not data containers.** Market/price data belongs in the user message (the `context_json` argument to the builder), never baked into a system-prompt constant.
- **Personality prompts must reference `action`, `confidence`, `capital_flow_score`, and `reasoning` by name** — `PersonalityDecisionService` parses these fields by name.
- **Game-theory and market-maker prompts must instruct a non-empty `disclaimer` field** with the fixed text `"Simulated analysis only. Not financial advice."`.
- `PERSONALITY_SYSTEM_PROMPTS` is keyed by `FinancialPersonalityType.value` — one entry per personality type.
- `build_*_prompt(context_json: str) -> str` accepts a JSON-serialized `SimulationContext` and returns the user message.
- **The population summary lines live in `population_summary.py`, not in the agents.** `MarketMakerAgent` and `GameTheoristAgent` each render the crowd as a single line of prompt text; both builders live here so the two cannot drift apart. Nullable inputs (the herding fields) are **omitted entirely** rather than rendered as `None` — a prompt is never handed a value that was not measured.
- **Two volatility numbers reach these prompts and mean different things.** `volatility` is the latest bar's intraday range (the `liquidity_hunt_zone` formula is anchored to it); `market_stats.realized_vol_pct` is the close-to-close σ over the window. Any prompt referencing either must name which one.
- **The newspaper fields carry the same null discipline (plan 014).** Personality prompts document `newspaper_sections` (the archetype's slice); scenario/MM/GT prompts document `newspaper_digest` (the full paper). Every mention states that null = the paper (or that theme) was unavailable — missing information, never "no news today". The distillation prompt (`ai/prompts/crypto/newspaper_digest_prompt.py`) enforces the producing side: a theme with nothing usable is `null`, never a written-out "quiet day".
- **The engine-mapper prompt (plan 007) asks for signals, never parameters.** `engine_mapper_prompt.py` instructs four bounded floats + a `rationale` and explicitly forbids emitting engine parameters, prices, or predictions; it restates the two-volatilities distinction and tells the model to pull toward `0.0` (and uncertainty up) when evidence is thin — nulls mean less evidence, not guesses.

## Crowd Analyst Prompt (plan 015 follow-up)
- `crowd_analyst_prompt.py` is the only narrator in the pipeline. It receives the ledger's numbers and one-line headlines (never full newspaper text, never a prior narrative) and returns six prose/list fields. **It may not write a number that is not in its input, may not call a direction, and may not produce a probability, target or forecast.** `watch_tomorrow` items are conditions ("if X, trigger Y fires, Z dollars move"), never predictions. The disclaimer is pinned by the service to the fixed text.

## Persona Prompts (plan 015)
- `persona_prompts.py` holds one system prompt per archetype and `build_persona_user_prompt(payload)`, which serialises the seven fixed blocks in order and emits missing blocks as `null`. The person (code, backstory, traits, wallet, pages, journal) is always user-message data; the archetype constant never contains a person.
- **Triggers are listed in priority order with a stated PRIORITY rule, size ranges, and a CAPS line that mirrors `ai/config/crowd_config.py`.** The ledger enforces the caps regardless; keep the numbers in sync so the model sizes honestly.
- **Three worked examples per archetype (BUY / SELL / HOLD) with wallet states**, at least one refusing the obvious call in character, and one showing a trigger conflict resolved by priority. `tests/unit_tests/crowd/test_persona_agent.py` pins the contract.
- The output field is `journal`, not `reasoning`: first person, 1-2 sentences, cites a number from the input. It is stored and read back to the same person tomorrow as `my_journal`.
