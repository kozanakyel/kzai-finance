# KZAI Finance — Claude Code Project Instructions

This file is automatically loaded by Claude Code at session start. It contains project-specific
rules, architecture context, and patterns that override default Claude Code behavior.

---

## Project Overview

KZAI Finance is a two-phase institutional crypto intelligence platform:

- **Phase 1**: Bloomberg-style daily financial report pipeline (price data → news → sentiment → XGBoost → PDF/MD)
- **Phase 2**: Financial market simulation engine (6 behavioral personality agents → population pressure → game theory + market maker → `SimulationResult`)

- **Phase 3A (complete)**: metrics + validation layer — `core/analytics` stylized facts (WS1), context enrichment + herding (WS4), append-only `simulation_runs` persistence (WS2), track-record evaluator + `evaluate` CLI (WS3), daily runner (WS0), Streamlit app (WS5)
- **M2 (complete)**: numeric population engine — `ai/engine/` (pure numpy, zero LLM, seeded; plan 006) + `main.py engine-realism` CLI. Exit criterion (fat tails + volatility clustering) **MET** with the realism-tuned default θ (2026-07-24, verified on four seed bases). Plan 007 shipped: `EngineParameterMapperAgent` (one daily LLM call → four bounded signals) + pure `ai/engine/parameter_mapping.signals_to_params()` tilt + `main.py engine-map` CLI (`--signals` = $0 bypass). Plan 008 shipped (2026-07-25): ephemeral playground page `app/pages/5_Population_Engine.py` (signal/θ sliders → `signals_to_params` → engine live, $0; one confirm-gated mapper click) + `app/engine_service.py` + first app-layer tests.
- **M3 (complete, plan 009, 2026-07-25)**: GA calibration — `ai/engine/calibration/` (pure numpy, zero I/O; tournament k=2 · crossover 0.7 · mutation 0.05 · elitism 2 · warm start; common-random-number fitness = `stylized_facts_distance` over fixed seeds; walk-forward gate on the most recent 150 closes with fresh seeds) + `main.py engine-calibrate` (streams `outputs/calibration/<run>/generations.jsonl`, writes `theta.json` + `result.json` with the MET/NOT-MET verdict) + `engine-realism --params-file` + `app/pages/6_GA_Calibration.py` ($0 artifact reader; launches nothing). `EngineParams` defaults stay pinned — calibrated θ is an explicit artifact. **Core-logic + demo scope is complete**; deferred to later plans: trading bots, report PDF simulation section, public deploy.
- **Plan 010 (complete, 2026-07-25)**: calibration persistence + daily engine verdict — append-only `calibration_runs` table (UUID PK, non-unique `(symbol, calibration_date)` index; θ as JSONB; `engine-calibrate` persists, `scripts/backfill_calibration_runs.py` imports old run dirs) + daily $0 numeric forecast: `main.py engine-forecast` / a `daily_run.py` engine step pull the latest MET θ (`fetch_latest_met_calibration`), tilt it with the mapper (`run(context, base=θ)`; `--no-llm` = $0), run 64 seeded replications and persist the agreement-fraction verdict (`ai/engine/forecast.py derive_forecast`, ties → NEUTRAL) into `simulation_runs` as **`engine-numeric-v1`**. Home.py is pinned to `SIMULATION_ENGINE_VERSION` (the numeric verdict is a secondary line); page 6 merges DB rows with the file scan on `run_dir`.

- **Plan 011 (complete, 2026-07-25)**: customer behavioral report — daily Glassnode/Bloomberg-style PDF (EN/TR/DE) assembled **entirely from DB rows** ($0 base): latest LLM-chain `simulation_runs` row (MM + game-theory tables are the centerpiece), latest `engine-numeric-v1` verdict, latest MET calibration, track record with baselines/denominator/exclusions. One new `CustomerNarrativeAgent` (1 LLM call, EN canonical) + post-hoc translation service for TR/DE (never raises → ships EN); static trilingual glossary; `main.py customer-report` CLI + confirm-gated one-click `app/pages/7_Customer_Report.py`.

- **Plan 013 (complete, 2026-08-01)**: weekly review narrative — `weekly-report --narrative` spends exactly 1 LLM call (`WeeklyReviewAgent` / `WEEKLY_REVIEW_CONFIG`, EN, deterministic fallback) to write the expert weekly review (misses named by date, pending calls stay pending, next week = the stored scenarios with invalidation conditions) into the digest MD + console, plus a **PDF** via `infra/reporting/weekly_pdf_renderer.py` (subclasses the plan-011 renderer; $0 reportlab; written next to the MD by CLI and app; digest-only reruns never clobber a narrative report). New `app/pages/8_Weekly_Report.py`: live digest ($0) + one confirm-gated Generate button + PDF/MD downloads + inline browsing of stored weekly reports (`render_weekly_markdown` in the chain is the shared CLI/app formatter; the digest's default engine prefers the LLM chain over `engine-numeric-*` within the window). App honesty fixes: GA page labels `fake:%`-source runs and defaults to the newest real run; Home announces (not hides) its fallback when the pinned engine version has no rows; dashboard defaults to the newest LLM-chain run; Track Record page gained the short/medium bias selector. `KZAI-DailySim-Retry` (21:00) backs up the 18:05 cron.

- **Plan 014 (complete, 2026-08-01)**: daily newspaper — the previously unwired `NewspaperAgent` (1 query-gen call + 6 parallel searches: Tavily/Groq/OpenAI-web/Sonar/xAI-web/xAI-X) now runs once daily, is distilled by 1 LLM call (`NewspaperDigestService`, six nullable themes) and persisted in the per-day upsert table **`daily_newspapers`** (composite PK — input data, NOT append-only). Each personality archetype reads only ITS sections (`PERSONALITY_NEWSPAPER_SECTIONS` in `simulation_config.py`; the agent swaps `newspaper_digest` for a `newspaper_sections` slice); scenario/MM/GT read the full digest. Enrichment, never a dependency: cache-first + forward-only creation (`ai/chains/daily_newspaper_chain.py`, never raises; the 21:00 retry heals from the 18:05 row; failed distillation re-distills from the stored payload at $0 search cost); missing paper = `newspaper_digest: null` + context warning. Engine version bumped to **`phase3c-newspaper`** (clock restarted while phase3b was days old). Surfaces: `main.py newspaper`, a `{symbol}:paper` daily_run step (~$0.08/day), `app/pages/9_Daily_Newspaper.py` ($0 reader).

- **Plan 012 (complete, 2026-08-01)**: weekly evaluation cadence + fake-θ fix — `fetch_latest_met` now excludes `source LIKE 'fake:%'` (a `fake:default` smoke run's MET verdict had steered every daily engine forecast 07-25 → 07-31); engine versions bumped to **`phase3b-horizons`** (MM/GT prompts now pin short-term = next 1–2 daily closes, long-term = 1–2 weeks) and **`engine-numeric-v2`** (θ basis back to the tuned default) — both track-record clocks restarted 2026-08-01. `evaluate --bias medium` scores `final_medium_term_bias` at a 7-day horizon; new `main.py weekly-report` (+ pure `ai/ml/weekly_digest.py`) digests each closed week (day rows, missed-day count, realized week move, short@1d + medium@7d) into console + `outputs/weekly/<SYMBOL>/`. Daily runs stay the data backbone; weekly is the customer-facing cadence.

The full architecture and pipeline are documented in:
- `AGENTS.md` — repo guide, rules, pipeline flow (always read this first)
- `docs/README.md` — direction hub: `ROADMAP.md`, value proposition canvas, numbered step-plans in `docs/plans/`
- `README.md` — product overview, Mermaid diagrams, Mermaid flow charts
- `ai/agents/simulation/AGENTS.md` — simulation agent details and impact formula
- `ai/schemas/simulation/AGENTS.md` — simulation schema hierarchy
- `ai/prompts/AGENTS.md` — prompt design rules (all pipelines, incl. simulation)
- `ai/services/simulation/AGENTS.md` — service interface rules
- `ai/engine/AGENTS.md` — numeric population engine invariants (M2)
- `infra/services/providers/AGENTS.md` — price provider abstraction

---

## Before Making Any Changes

1. Read `AGENTS.md` for cross-cutting rules (12 rules that apply everywhere)
2. Check the relevant sub-module `AGENTS.md` for the area you're modifying
3. Run existing tests to confirm baseline: `venv/Scripts/python.exe -m pytest tests/unit_tests/ -s`

---

## Architecture Rules (Non-Negotiable)

- `core/` has **no external dependencies**. Never add `import` from `infra/` or `ai/` inside `core/`. `core/analytics/` is `math` + pydantic only — **no numpy**.
- **Statistics are nullable, never invented.** `core/analytics` returns `None` when a window is too short and lists it in `skipped_metrics`. The same rule applies downstream: `SimulationContext.rsi`, `market_stats.*` and the herding fields stay `None` rather than falling back to `0.0`.
- **Two different "volatility" numbers reach the simulation.** `SimulationContext.volatility` is the latest bar's intraday range `(high−low)/open×100`; `market_stats.realized_vol_pct` is close-to-close σ over the window. Never substitute one for the other, and name which one you mean in prompts.
- **Prompts live only in `ai/prompts/`**. Never write LLM prompt strings inline in agents or services.
- **Services expose `execute(prompt: str)`**. No other public methods except `__init__`.
- **`AI_SETTINGS` for model names**. Never hardcode `"gpt-5-mini"` or any model name in agents/services — use `AI_SETTINGS.*_CONFIG`.
- **Never set a `max_tokens` below `MIN_COMPLETION_TOKENS` (10k).** It maps to `max_completion_tokens`, which on gpt-5 models budgets reasoning *and* output together; too small and the model emits nothing, producing a bare `json.loads` error that points nowhere near the cause.
- **`ensure_ascii=False`** on all `json.dumps()` calls.
- **Agents catch all exceptions** and return fallback Pydantic models. Never let an agent raise to the caller.
- **`PopulationSimulationAgent` and `SimulationReportAgent` have zero LLM calls** — do not add any.
- **`simulation_runs` is append-only.** Per-run UUID PK, non-unique `(symbol, simulation_date)` index. Never key it by `(symbol, date)` like the other tables — that would let a re-run overwrite a published verdict. Persist *after* the chain completes; a failed write warns and returns `None`, never raises.
- **`ai/engine/` is pure numpy, zero LLM, fully seeded.** The population engine never calls a service or the network; numpy never escapes its DTOs (python floats only); `GENE_SPECS` is a pinned chromosome contract; the realism exit criterion is *reported* by `main.py engine-realism`, never asserted in a unit test.
- **Never report a hit rate without its baselines, its denominator, and its exclusions.** `ai/ml/track_record.py` scores XGBoost / always-UP / persistence on the identical day set, segments by `engine_version`, keeps one run per day, and flags samples below 30 days. Any new surface that quotes accuracy (WS5 pages, reports, write-ups) carries the same three policies — a bare accuracy number is the black box this product exists to replace.

---

## Code Style Expectations

- Pydantic `BaseModel` for all DTOs, responses, and schemas — never `dataclasses` or plain dicts
- `asyncio.to_thread()` for all sync client calls (Binance, CCXT, yfinance)
- Async functions for all agent `run()` and service `execute()` methods
- Type hints everywhere — `list[T]` not `List[T]`, `X | None` not `Optional[X]`
- `from __future__ import annotations` at the top of every new file
- No `print()` in library code — use `get_logger()` from `infra/libs/logger.py`

---

## Test Infrastructure

- `tests/unit_tests/` — unit tests with mocked LLM (use `unittest.mock.AsyncMock`)
- `tests/integration_tests/` — integration tests (mocked LLM services, real schemas)
- `tests/agent_tests/` — live API call tests (Binance, OpenAI, etc.)
- `pytest.ini`: `asyncio_mode = auto` — all async tests work without `@pytest.mark.asyncio` decorator
- **No test mocks for DB by default** — tests use real Supabase (see conftest.py fixtures)
- When writing unit tests for simulation agents, mock at the **service level** (e.g., `PersonalityDecisionService.execute`), not at the HTTP level

---

## Price Data Provider

All price data flows through `IFinancialDataProvider`. Do NOT import `BinanceService` directly in new code.

```python
# Wrong (old pattern)
from infra.services.binance_service import BinanceService

# Correct
from infra.services.providers.factory import create_price_provider
provider = create_price_provider()
bars: list[OHLCVBar] = await provider.get_ohlcv("BTCUSDT", "1d", start, end)
```

Default provider order: `yfinance → Binance → CCXT` (configured via `settings.price_provider_order`). yfinance leads because it needs no API key and matches Binance's stylized facts to ~1.7%.

**A feature must mean the same thing whichever provider supplied the bar.** `buy_sell_ratio` is *not* an XGBoost input: only Binance exposes the taker split, and `PriceAgent` writes a neutral `1.0` for the others where Binance writes a measured ~0.5 — the column encoded provider identity, not market behaviour. It is still stored and still shown in reports.

---

## Adding a New Simulation Agent

Follow this order:
1. Define schema in `ai/schemas/simulation/` (new `.py` file or extend existing)
2. Write prompt in `ai/prompts/simulation/` (system prompt + `build_*_prompt()` function)
3. Write service in `ai/services/simulation/` (`execute(prompt: str) -> Schema`)
4. Write agent in `ai/agents/simulation/` (`run(context: SimulationContext) -> Schema`)
5. Write unit test (mock `execute()` at the service class level)
6. Update `FinancialSimulationChain` if the agent needs to be wired into the pipeline
7. Update `ai/agents/simulation/AGENTS.md` with the new agent

---

## Common Patterns

### Calling an LLM service from an agent
```python
async def run(self, context: SimulationContext) -> MySchema:
    prompt = build_my_prompt(context.model_dump_json())
    try:
        raw = await self._service.execute(prompt)
        return MySchema.model_validate_json(raw)
    except Exception as exc:
        logger.warning("my_agent failed: %r — returning fallback", exc)
        return MySchema(...)  # fallback
```

### Building a SimulationContext from a MarketSnapshot
```python
from ai.chains.financial_simulation_chain import build_simulation_context
context = build_simulation_context(snapshot)
```

### Running the full simulation
```python
from ai.chains.financial_simulation_chain import FinancialSimulationChain
chain = FinancialSimulationChain()
result: SimulationResult = await chain.run(snapshot)
```

---

## Environment Variables (key ones)

| Variable | Purpose |
| :--- | :--- |
| `OPENAI_API_KEY` | OpenAI LLM + web search |
| `PERPLEXITY_API_KEY` | News research |
| `BINANCE_API_KEY` / `BINANCE_SECRET_KEY` | Price data (primary provider) |
| `TAVILY_API_KEY` | Web evidence fallback |
| `WEB_UNLOCKER_BRIGHTDATA_API_KEY` | Paywalled content scraping |
| `GROQ_API_KEY` | Fast LLM fallback |
| `SUPABASE_CONNECTION_STRING` | PostgreSQL (Supabase pooler) |
| `PRICE_PROVIDER_ORDER` | Override provider chain (e.g. `yfinance,ccxt` for sandboxes) |

---

## Output Artifacts

Reports are written to `outputs/reports/{SYMBOL}/{DATE}/`:
- `report.md` — Markdown
- `report.pdf` — PDF (navy theme, page headers)
- `manifest.json` — artifact paths + metadata
- `charts/*.png` — 5 matplotlib charts

---

*For informational purposes only. Not financial advice.*
