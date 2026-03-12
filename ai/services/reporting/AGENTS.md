# AI Reporting Services Guide

## Scope
Three services used exclusively by `ReportAgent`: web research aggregation, LLM report writing, and post-hoc translation.

## Files

### `report_research_service.py` — ReportResearchService
- `research(symbol, asset, report_date, latest_close, max_sources)` → `EvidenceBundle`
- Runs three concurrent calls via `asyncio.gather`: OpenAI web search + Tavily search + Perplexity macro context
- Tavily fallback: if `time_range="day"` returns zero results, retries with `time_range="week"`
- BrightData fallback: called for individual URLs where Tavily extraction returned no `raw_content`
- Returns `EvidenceBundle` with ranked `EvidenceItem` list + warnings for failed sources

### `report_writer_llm_service.py` — ReportWriterLLMService
- Constructor uses `AI_SETTINGS.REPORT_WRITER_CONFIG` (OpenAI GPT-5-mini, JSON mode)
- `generate(snapshot, evidence)` → `DailyReportResponse`
- Sends `MarketSnapshot` + `EvidenceBundle` as JSON context; expects 6 narrative sections + risk matrix + scenarios + citations
- Raises `ExternalAPIError` on failure — `ReportAgent` catches and calls `_fallback_sections()`

### `report_translation_service.py` — ReportTranslationService
- `translate(report, target_language)` → `DailyFinancialReport`
- Serializes all narrative fields of `DailyFinancialReport` to JSON, sends to OpenAI for translation
- Preserves: JSON structure, URLs, tickers (BTC, ETH), prices, probabilities, proper nouns
- Returns original report unchanged on any LLM failure (silent graceful degradation)

## Rules
1. All three services accept injected dependencies at construction (default to real instances).
2. `ReportResearchService` runs OpenAI + Tavily + Perplexity **concurrently** — keep them in `asyncio.gather`.
3. BrightData is last-resort only — called per-URL when Tavily has no raw content; never as primary.
4. `ReportWriterLLMService` raises on failure; `ReportAgent._fallback_sections()` is the safety net.
5. `ReportTranslationService.translate()` must never raise — always return a valid report.
6. Use `AI_SETTINGS.REPORT_WRITER_CONFIG`; never hardcode model or token limits in these files.
