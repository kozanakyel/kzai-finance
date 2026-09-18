# AI Agents Guide

## Scope
Cache-first data agents (`PriceAgent`, `SentimentAgent`, `NewsAgent`, and the
newspaper agent behind the daily paper) plus the crowd's `simulation/persona_agent.py`.
Each data agent checks the DB for existing records, fetches only missing dates, then
upserts. Agents never raise — they catch, log, and return fallbacks. `ReportAgent`
and `reporting/` were deleted on 2026-09-18 with the six-archetype chain.

## Rules
1. **Agents accept optional injected services at construction** (dependency injection
   for tests); defaults wire to real services.
2. **Cache hit = DB record count matches requested `days`.** Any shortfall triggers a
   full missing-date fetch.
3. **Never raise from an agent** — always return a valid fallback domain object
   (placeholder news, zero-score sentiment, a flagged HOLD decision).
4. **`PriceAgent` uses `IFinancialDataProvider` via `create_price_provider()` — never
   `BinanceService` directly.** Provider selection/fallback is the provider layer's job;
   the agent only consumes `OHLCVBar` output. When a provider omits the taker split,
   `buy_sell_ratio` defaults to `1.0` (neutral).
5. **Data agents own their DB writes; the crowd chain owns the crowd's.** `PersonaAgent`
   writes nothing — the chain appends the run and its persona rows in one transaction.
