# ai/prompts/simulation — Simulation LLM Prompts

## Purpose

All LLM prompts used by the financial simulation agents. This module follows the project-wide rule:
**all prompt strings live in `ai/prompts/` — never inline in agents or services.**

## Files

| File | Contents |
| :--- | :--- |
| `personality_prompts.py` | `PERSONALITY_SYSTEM_PROMPTS: dict[str, str]` — one entry per personality type + `build_personality_prompt(context_json)` |
| `scenario_prompt.py` | `SCENARIO_GENERATOR_SYSTEM_PROMPT` + `build_scenario_prompt(context_json)` |
| `game_theory_prompt.py` | `GAME_THEORY_SYSTEM_PROMPT` + `build_game_theory_prompt(context_json)` |
| `market_maker_prompt.py` | `MARKET_MAKER_SYSTEM_PROMPT` + `build_market_maker_prompt(context_json)` |

## Prompt Design Rules

1. **System prompts are templates, not data containers.** Never embed price data or news in a system prompt constant. Market data belongs in the user message (the `context_json` argument to the builder function).
2. **All personality prompts must reference `action`, `confidence`, `capital_flow_score`, and `reasoning` fields** — the `PersonalityDecisionService` parses these fields by name.
3. **All prompts instruct JSON-only output.** Every system prompt must end with an instruction to return only valid JSON matching the corresponding schema.
4. **`disclaimer` required in game theory and market maker prompts.** The system prompt must instruct the LLM to always include a disclaimer field with fixed text: `"Simulated analysis only. Not financial advice."`.
5. **`build_*_prompt(context_json)` functions** accept a `str` (JSON-serialized `SimulationContext`) and return a `str` ready to pass as the user message to the LLM service.

## Personality Prompt Keys

The `PERSONALITY_SYSTEM_PROMPTS` dict uses `FinancialPersonalityType.value` as keys:

```python
{
    "fomo_trader": "...",
    "methodical_investor": "...",
    "whale_accumulator": "...",
    "cautious_investor": "...",
    "speculator": "...",
    "panic_seller": "...",
}
```
