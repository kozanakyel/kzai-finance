# Repo Guide

## Purpose
- `core/` — domain models, interfaces, enums, exceptions, settings, and `core/analytics` (stylized-facts statistics). No external deps beyond pydantic.
- `infra/` — DB persistence, LLM adapters, external APIs (Binance/yfinance/CCXT/Tavily/BrightData), report renderers, price providers.
- `ai/` — agents (orchestrators), chains (pipelines), LLM services, ML pipeline, prompts, simulation engine.
- `tests/` — async pytest coverage with cost-tiered fixtures (see `tests/AGENTS.md`).
- `docs/` — direction and product docs: `ROADMAP.md`, `VALUE_PROPOSITION_CANVAS.md`, and numbered step-plans under `docs/plans/` (see `docs/README.md`).

## Layer Dependency Direction
```text
ai/     ->  core/ + infra/
infra/  ->  core/ only
core/   ->  nothing (no cross-layer imports)
```
This is the single non-negotiable structural invariant. `core/` never imports from `infra/` or `ai/`.

## Two-Phase Product
- **Phase 1 (analysis + report):** price → news → sentiment → XGBoost prediction → web-research → report writer → Markdown/PDF artifacts.
- **Phase 2 (simulation, optional):** a `MarketSnapshot` drives behavioral personality agents → population pressure → market-maker + game-theory analysis → `SimulationResult`. Since plan 014 a daily multi-source **newspaper** (`NewspaperAgent` → distilled digest, persisted in `daily_newspapers`) enriches the context, sliced per archetype — created forward-only by the daily cron, read-only everywhere else.

The CLI (`main.py`) exposes `analysis`, `report` (with `--simulate`), `simulation`, `newspaper`, `metrics`, `evaluate`, `weekly-report`, and `customer-report` subcommands; run `python main.py <cmd> --help` for current flags. Do not restate flag lists here — they live in the argparse definition. **Adding a subcommand means adding it to the whitelist in `parse_args` too** — an unrecognised first token is silently rewritten to `analysis`, so a missing entry runs the wrong pipeline instead of erroring.

## Cross-Cutting Rules
1. **Never hold a DB session open during an LLM call.** Close the UoW context first, then call the LLM — DB connections must not idle across network latency.
2. **Binance and CCXT clients are sync.** Always wrap their calls in `asyncio.to_thread()` so the event loop is not blocked.
3. **Cache-first.** Agents check the DB before calling external APIs; only missing dates trigger fetches.
4. **`AI_SETTINGS` is the single source of truth for models.** Never hardcode a model name in an agent or service — read it from `AI_SETTINGS.*_CONFIG`.
5. **Upsert only.** All DB writes use `ON CONFLICT DO UPDATE`; never plain `INSERT` — pipelines re-run over overlapping dates.
6. **Agents never raise.** Catch all exceptions, log a warning, return a valid fallback model. Simulation agents always return their schema type even on total LLM failure.
7. **Pydantic for all schemas.** Response models, DTOs, and payload contracts are `BaseModel` classes, never dataclasses or raw dicts.
8. **Prompts live only in `ai/prompts/`.** Never inline prompt strings — system prompts, user prompts, and builder functions all live under `ai/prompts/`.
9. **AI services expose one method: `execute(prompt: str)`.** The `prompt` is always a `json.dumps({...}, ensure_ascii=False)` string; the `execute()` docstring defines the expected JSON input schema.
10. **`ensure_ascii=False` everywhere.** Every `json.dumps()` producing an LLM prompt or payload must set it, or non-ASCII market/news text corrupts.
11. **`PopulationSimulationAgent` and `SimulationReportAgent` make zero LLM calls.** They are pure math/aggregation — adding an LLM call here is a design violation.
12. **`IFinancialDataProvider` hides provider formats.** All providers accept Binance-format symbols; internal `normalize_symbol()` converts. Callers never see provider-specific formats.
13. **Statistics are nullable, never invented.** `core/analytics` returns `None` for any metric its window is too short to support and records it in `skipped_metrics`. Do not substitute a default; downstream code must render `n/a`.
14. **One implementation of `stylized_facts_distance`.** It is the `metrics` drift score. Change it in `core/analytics/stylized_facts.py` only — see `docs/plans/001-stylized-facts-foundation.md`.
15. **The ledgered crowd (plan 015) is the daily pipeline since 2026-09-17; the six-archetype chain is kept for history and by-hand runs but is no longer scheduled.** `ai/chains/crowd_simulation_chain.py` runs 36 named personas with wallets (`personas`, `crowd_runs`, `persona_days`); every order is applied by `core/crowd/ledger.py`, aggregation, the market-maker book and the payoff matrix are computed in `core/crowd/aggregate.py`, and **no language model votes on the verdict**. `crowd_runs` / `persona_days` are append-only like `simulation_runs`; a persona's current state is its latest `persona_days` row. Runs carry `mode` = `live` | `replay` (a replay re-reads the paper stored on that day, never searches). See `docs/plans/015-ledgered-crowd.md`.
16. **`ai/engine/` and the XGBoost model no longer exist.** The numeric population engine (M2), the GA calibrator (M3), the parameter mapper, the daily numeric forecast, and the XGBoost prediction pipeline were all removed 2026-08-15 after the measured audit (`docs/notes/2026-08-14-reality-audit.md`). Historical rows they wrote (`engine-numeric-*`, `ml_prediction` echoes, `calibration_runs`) are retained and still scored on their own segments — append-only logs are never rewritten.

## Simulation Ordering Constraint
The simulation runs the market-maker agent **before** the game-theorist agent: the game theorist consumes the market maker's decision as input. The two therefore **cannot be parallelized**. Population pressure aggregation runs its six personality agents concurrently, but this market-maker → game-theorist dependency is sequential.

## Simulation Invariants
- `market_impact = capital_share × confidence` — computed in `FinancialPersonalityAgent` after the LLM responds, never by the LLM itself. **`population_share` is deliberately not a factor:** `capital_share` is the cohort's share of *total* market capital (the shares sum to 1.0), so it already accounts for cohort size; multiplying by `population_share` squared the weighting and penalised cohorts for being small. `population_share` remains a live field — the LLM reads it as context. See [docs/plans/002-market-impact-formula.md](docs/plans/002-market-impact-formula.md).
- Buy + sell + hold pressure sum to ≈ 1.0 — enforced in `PopulationSimulationAgent`.
- `disclaimer` fields on `GameTheoryEvaluation` and `MarketMakerDecision` are always non-empty, including fallback paths.
- `SimulationContext` is immutable — attach scenarios via `model_copy(update=...)`.

## Process
- New report feature: define the domain model in `core/domain/` first, then wire services in `ai/`, then render in `infra/reporting/`.
- New simulation agent: schema in `ai/schemas/simulation/` → prompt in `ai/prompts/` → service in `ai/services/simulation/` → agent in `ai/agents/simulation/`.
- Symbols are always Binance style (`BTCUSDT`); convert with `utils/symbols.py`.

## Sub-module AGENTS.md Files
- `core/AGENTS.md` — domain model rules and layering
- `infra/AGENTS.md` (+ `infra/db`, `infra/services`, `infra/services/providers`, `infra/reporting`, `infra/llm`)
- `ai/AGENTS.md` (+ `ai/agents`, `ai/agents/simulation`, `ai/chains`, `ai/evaluation`, `ai/prompts`, `ai/services/reporting`, `ai/services/simulation`, `ai/schemas/simulation`)
- `tests/AGENTS.md` — cost tiers and mock policy

*For informational purposes only. Not financial advice.*
