# AI Crypto Prompts Guide

## Scope
LLM prompt templates for the analysis pipeline. Pure string constants and builder functions — no I/O, no imports from `infra/`.

## Files

### `news_prompt.py`
- `NEWS_SYSTEM_PROMPT` — instructs 5-category intelligence brief: MACRO, REGULATORY, INSTITUTIONAL, ON-CHAIN, TECHNICAL; each entry includes impact rating (HIGH/MED/LOW) and price implication
- `build_news_user_prompt(target_date_iso, asset)` → `str` — user turn requesting daily brief for a specific date and asset

### `sentiment_prompt.py`
- `SENTIMENT_SYSTEM_PROMPT` — rubric for scoring 5 float fields (-1.0 to +1.0) with 3 few-shot examples: bearish macro, bullish crypto, event-risk paralysis; instructs JSON output with `politics_score`, `fed_score`, `trader_score`, `bitcoin_score`, `overall_score`, `explanation`

### `report_writer_prompt.py`
- `REPORT_WRITER_SYSTEM_PROMPT` — Bloomberg/Goldman-style institutional research rules + JSON output schema + 11 writing rules + full mock example
- `build_report_writer_prompt(snapshot, evidence)` → `str` — formats `MarketSnapshot` + `EvidenceBundle` as JSON context for the report writer
- `FEATURE_LABELS` — dict mapping raw feature names to human-readable labels (e.g., `"close"` → `"spot closing price"`)

## Rules
1. Update prompts here only — services pick them up via `AI_SETTINGS`; do not inline prompt strings in service files.
2. Adding a new few-shot example to `sentiment_prompt.py` is safe and encouraged when calibration drifts.
3. `FEATURE_LABELS` must stay in sync with `ModelTrainer.FEATURE_NAMES` — same 10 keys.
4. System prompts are module-level constants; user prompt builders are functions. Do not mix these patterns.
