# AI Agents Guide

## Scope
Cache-first orchestrators (PriceAgent, NewsAgent, SentimentAgent, ReportAgent). Each checks the DB for existing records, fetches only missing dates, then upserts. Agents never raise — they catch, log, and return fallbacks.

## Rules
1. **Agents accept optional injected services at construction** (dependency injection for tests); defaults wire to real services.
2. **Cache hit = DB record count matches requested `days`.** Any shortfall triggers a full missing-date fetch.
3. **Never raise from an agent** — always return a valid fallback domain object (placeholder news, zero-score sentiment, zero-confidence NEUTRAL prediction, `_fallback_sections()` report).
4. **`PriceAgent` uses `IFinancialDataProvider` via `create_price_provider()` — never `BinanceService` directly.** Provider selection/fallback is the provider layer's job; the agent only consumes `OHLCVBar` output. When a provider omits the taker split, `buy_sell_ratio` defaults to `1.0` (neutral).
5. **`ReportAgent` is the only agent that touches `infra/reporting/`.** PriceAgent, NewsAgent, SentimentAgent are pure data agents.
6. **`manifest.json` is written by `ReportAgent`, not by renderers** — renderers only return artifact paths.
