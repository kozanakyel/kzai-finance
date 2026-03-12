# Infra Services Guide

## Scope
External API clients: market data, web search, content extraction, and semantic search.

## Files
- `binance_service.py` — `BinanceService`; sync python-binance client; fetches hourly klines and daily aggregates; explicitly strips proxy env vars for direct connection
- `tavily_service.py` — `TavilyService`; async `search()` + `extract(urls)`; finance topic, advanced depth; returns `TavilySearchResult` / `TavilyExtractResult` dataclasses
- `brightdata_service.py` — `BrightDataWebUnlockerClient`; fetches paywalled HTML/Markdown via BrightData proxy; last-resort fallback in `ReportResearchService`
- `brightdata_youtube_service.py` — `BrightDataYouTubeService`; YouTube transcript extraction via BrightData dataset API
- `vector_db_service.py` — `VectorDBService`; wraps `IVectorRepository` (pgvector); not in main report pipeline — available for RAG features

## Rules
1. **`BinanceService` is sync** — always call via `asyncio.to_thread()`; never `await` directly.
2. Never add proxy configuration to `BinanceService`; it must use a direct connection (proxy env vars are stripped).
3. `TavilyService.search()` should be retried with `time_range="week"` if `time_range="day"` returns zero results (handled in `ReportResearchService`).
4. BrightData API key env var: `WEB_UNLOCKER_BRIGHTDATA_API_KEY` (not `BRIGHTDATA_API_KEY`).
5. BrightData YouTube: `transcript` field = raw string; `formatted_transcript` = list of `{start_time, end_time, duration, text}`; must pass `transcription_language="English"` to get formatted transcript.
6. BrightData YouTube profile API returns async `snapshot_id` — requires polling; transcript API is synchronous.
7. `VectorDBService` is not used in `crypto_analysis_chain` or `daily_report_chain`; do not add it there without explicit design intent.
