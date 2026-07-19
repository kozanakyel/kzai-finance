# AI Layer Guide

## Scope
Orchestration agents, workflow chains, LLM-backed services, the ML pipeline, prompts, and structured output schemas. May import from both `core/` and `infra/`.

## Key Rules
1. **Cache-first.** Agents check the DB before any external API call; only missing dates trigger fetches.
2. **Never hold a DB session during an LLM call.** Close the UoW context before any `await` on an LLM service.
3. **`AI_SETTINGS` is the model authority.** Never hardcode a model name — read from `AI_SETTINGS.*_CONFIG`. Model choices, token limits, and `response_format` live in the config objects, not in service call sites.
4. **Agents never raise.** Catch all exceptions, log a warning, return a valid fallback domain object.
5. **Prompts live in `ai/prompts/` only** (see `ai/prompts/AGENTS.md`). Never inline prompt strings in a service or agent.
6. **Every `ai/services/` class exposes a single `execute(prompt: str)` method.** The `prompt` is always `json.dumps({...}, ensure_ascii=False)`; the `execute()` docstring defines the expected JSON input schema. No other public methods.
7. **`ensure_ascii=False` is mandatory** for every `json.dumps()` that produces an LLM prompt or payload.
8. **Chains are function-based, not classes** (the simulation chain is the one deliberate exception, since it holds agent instances). Every chain accepts a shared `store: IDataStore` so a single DB session is reused.
9. **The ML pipeline is stateless** — trained fresh each run, no model persistence to disk.

## Crypto Services (news + sentiment)
- Both take an `LLMModelServiceConfig` at construction — swap the config for testing without subclassing.
- Both **raise `ExternalAPIError`** on LLM/parse failure; the calling agent catches and returns a fallback. Services never fall back themselves.
- `response_format` is set in the config (e.g. JSON mode for sentiment), not passed inline at the call site.

## Config
Read service configs from the `AI_SETTINGS` singleton (`ai/config/ai_settings.py`). It is the source of truth for which model, token budget, and response format each service uses — do not restate those values in docs or code.
