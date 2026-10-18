# Infra Services Guide

## Scope
External API clients: market data (Binance), web search (Tavily), content extraction (BrightData web unlocker + YouTube), and semantic search (VectorDB).

## Rules
1. **`BinanceService` is sync** — always call via `asyncio.to_thread()`; never `await` it directly.
2. **Never add proxy configuration to `BinanceService`** — it must use a direct connection; proxy env vars are deliberately stripped.
3. **Tavily `search()` retries `time_range="week"` when `time_range="day"` returns zero results** (handled in `ReportResearchService`).
4. **The BrightData API key env var is `WEB_UNLOCKER_BRIGHTDATA_API_KEY`** — not `BRIGHTDATA_API_KEY`. A common misconfiguration.
5. **BrightData YouTube quirks:** `transcript` is a raw string; `formatted_transcript` is a list of timed segment dicts; you must pass `transcription_language="English"` to get the formatted transcript. The profile API returns an async `snapshot_id` requiring polling; the transcript API is synchronous.
6. **`VectorDBService` is not part of the daily pipeline** — it is available for RAG features. Do not wire it into the newspaper or crowd chains without explicit design intent.
7. **`TregService` (treg.to) never raises and never falls back by itself.** Treg does not switch provider on a direct endpoint id, so the order of providers is the caller's: run rungs through `first_usable`. Provider rate limits live in `PROVIDER_LIMITS`; add a provider's published limit there before routing a burst to it. Evaluation: `docs/notes/2026-10-18-treg-evaluation.md`.
