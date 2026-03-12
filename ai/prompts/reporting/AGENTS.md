# AI Reporting Prompts Guide

## Scope
Prompt templates for the report research and translation services. Pure string builders — no I/O.

## Files

### `macro_research_prompt.py`
- `MACRO_RESEARCH_SYSTEM_PROMPT` — macro analyst persona covering global markets with focus on digital assets; instructs prose output (no bullets), quantified impact (bps, %), and BTC directional implication
- `build_macro_research_prompt(report_date_iso, symbol)` → `str` — requests top 3 macro events from past 48h and their asset-specific implications

### `translation_prompt.py`
- `TRANSLATION_SYSTEM_PROMPT` — financial translator rules: preserve JSON key names, URLs, tickers (BTC, ETH, PAXG), numbers, proper nouns, standardized labels (HIGH/MED/LOW, Bull/Base/Bear); translate descriptive narrative text only
- `build_translation_prompt(json_str, target_language)` → `str` — sends full serialized report JSON and target language; expects JSON back with identical structure

## Rules
1. The translation prompt sends and receives **valid JSON** — never use it as plain-text completion.
2. Do not translate: JSON keys, URLs, tickers, numbers, probabilities, proper nouns, or standardized labels.
3. `MACRO_RESEARCH_SYSTEM_PROMPT` outputs prose (not JSON); do not add `response_format` for this service call.
4. Prompts are module-level constants or builder functions — no class wrappers needed.
