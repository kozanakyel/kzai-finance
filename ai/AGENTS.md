# AI Layer Guide

## Scope
- Keep agents focused on orchestration and fallback behavior.
- Keep LLM prompts under `ai/prompts/`.
- Keep structured LLM output schemas under `ai/schemas/`.
- Keep report, news, and sentiment logic in service classes, not in CLI code.

## Rules
- Reuse `AI_SETTINGS` instead of hardcoding model config.
- Prefer structured JSON responses from LLM-backed services.
- Chains should compose agents/services and return domain objects or simple dicts.
