# AI Reporting Services Guide

## Scope
Three services used exclusively by `ReportAgent`: web-research aggregation, LLM report writing, and post-hoc translation.

## Rules
1. **All three accept injected dependencies at construction** (default to real instances) so tests can substitute fakes.
2. **`ReportResearchService` runs OpenAI web search + Tavily + Perplexity concurrently** (`asyncio.gather`) — keep them concurrent; do not serialize.
3. **BrightData is last-resort only** — called per-URL when Tavily returned no `raw_content`; never as a primary source.
4. **`ReportWriterLLMService` raises `ExternalAPIError` on failure.** `ReportAgent._fallback_sections()` is the safety net — the service must not swallow failures itself.
5. **`ReportTranslationService.translate()` must never raise** — on any LLM failure it returns the original report unchanged (silent graceful degradation).
6. **Read model/token config from `AI_SETTINGS`** — never hardcode model names or token limits in these files.
