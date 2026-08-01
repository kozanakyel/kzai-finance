# Plan 014 — Daily Newspaper: multi-source news, persisted, read differently by each archetype

> **Status:** Implemented 2026-08-01.
> **Depends on:** plan 003 (context enrichment), plan 004 (persistence pattern), the previously
> unwired `NewspaperAgent` stack (`ai/agents/newspaper_agent.py`), and the `phase3b-nullsent`
> honesty fixes (nullable sentiment + threaded context warnings).
> **Engine version:** bumps the LLM chain to **`phase3c-newspaper`** — one bump, taken while the
> `phase3b-*` clock is days old, so the restart costs almost nothing.

---

## 1. Problem

The six personality agents are told to "read the news", but the context builder hands them at
most **3 items × 120 characters** of a mid-sentence Perplexity summary in a field misleadingly
named `news_headlines`. Meanwhile a fully built multi-source aggregator — `NewspaperAgent`
(1 LLM query-gen call + 6 parallel searches: Tavily, Groq Compound, OpenAI web, Perplexity
Sonar, xAI web, xAI X/Twitter) — sits wired into nothing, referenced only by tests.

Two consequences:

1. **Behavioral divergence is capped.** The FOMO trader and the panic seller react to the same
   360 characters. Real cohorts differ because they read *different pages of the same paper* —
   the social-pulse feed vs the macro column.
2. **Nothing the agents read is durable.** If the simulation's verdict was driven by a headline,
   that headline must be as auditable as the verdict (the anti-black-box thesis).

## 2. Design decisions

| # | Decision | Rationale |
| :-- | :-- | :-- |
| D1 | New table **`daily_newspapers`**, composite PK `(symbol, date)`, upsert | The newspaper is *input data* like `prices`/`news`/`sentiments` — one per day, re-creation overwrites. It is NOT an append-only verdict log; do not copy the `simulation_runs` shape. |
| D2 | **Distill before it touches a prompt.** One LLM call condenses the 6 raw sources into a per-theme digest (≤ ~500 chars each); only the digest enters `SimulationContext` | Raw sources are up to ~8–12k tokens each and the context is serialized into all 9 simulation calls. Raw injection would multiply input cost; the digest keeps it flat. |
| D3 | **Per-archetype slices.** Each personality receives only its configured newspaper sections (`PERSONALITY_NEWSPAPER_SECTIONS` in `ai/config/simulation_config.py`); MM / GT / scenario agents see the full digest | Differential information exposure is the behavioral point. The mapping is stated config next to the sensitivity traits, not hidden plumbing. |
| D4 | **Enrichment, never a dependency.** A missing paper never blocks or degrades the run beyond `newspaper_digest: null` + a context warning; prompts define null as *missing information, not a quiet news day* | The daily run is unrecoverable (no-backfill rule); the paper adds 3 new external providers of fragility. Rules 6 + 13 (never raise / never invent). |
| D5 | **Cache-first + self-healing retry.** `get_or_create_daily_newspaper` reads the DB first; the 21:00 retry cron finds the 18:05 row (or creates the missing one). If distillation failed but raw sources were stored, the next call re-distills **from the stored payload** — no new searches | Idempotent step, both crons, no duplicate search spend, reproducible inputs into a scored record. |
| D6 | **Forward-only.** A paper is only *created* for `date.today()`; past dates are read-only fetches | The searches hit the live web — a backdated paper is hindsight, the exact leak WS0 exists to prevent. |
| D7 | Availability is recorded, **not** versioned | `newspaper_digest` (or null) rides inside the persisted run payload's context. Missing input on a given day is the same engine having a degraded day — same `engine_version`, flagged in the payload, segmentable later. |

## 3. Data model

`core/domain/entities.py` — new `DailyNewspaper` entity (mirrors `NewsItem`/`DailySentiment`
style; no symbol on the entity, repo methods take it):

- `date`, `generated_at`
- `digest: dict[str, str | None]` — the 6 themes; a theme with no usable content stays `None`
- `queries: dict` — the LLM-generated search queries (audit)
- `payload: dict` — full `NewspaperResult.model_dump(mode="json")` (audit; nothing lost)
- `warnings: list[str]` — per-source failures + `distillation_failed` marker
- `sources_ok: int`, `sources_total: int` — quick health scalars

Themes are pinned in `ai/schemas/crypto/newspaper_digest.py::NEWSPAPER_THEMES` (the six
`NewspaperQueries` keys). `NewspaperDigest` is the distillation service's response schema —
six `str | None` fields, all nullable by rule 13.

**Migration:** `alembic/versions/20260801_0005_add_daily_newspapers.py`
(`down_revision="20260725_0004"`). Index `ix_daily_newspapers_symbol_date` like the other
per-day tables; PK `(symbol, date)`.

**Wiring (plan-004 pattern):** `INewspaperRepository` + `IDataStore.upsert_newspapers` /
`fetch_newspapers` → `DailyNewspaperORM` → `newspaper_mapper` → `NewspaperRepository` →
`uow.py` → `store.py`.

## 4. Distillation

- Prompt: `ai/prompts/crypto/newspaper_digest_prompt.py` — per theme ≤ ~500 chars, factual,
  no invention; a theme whose source failed or contains nothing usable → `null`. Sources are
  truncated to a per-source cap before prompting (they are inputs to a summary, not archives —
  the full text is already in `payload`).
- Service: `ai/services/crypto/newspaper_digest_service.py` — `execute(prompt) -> NewspaperDigest`,
  config `AI_SETTINGS.NEWSPAPER_DIGEST_CONFIG` (mini-class, JSON mode). Raises `ExternalAPIError`
  on failure; the *chain* catches (services may raise, agents/chains contain — rule 6).

## 5. The chain — `ai/chains/daily_newspaper_chain.py`

`get_or_create_daily_newspaper(symbol, target_date, store, create_if_missing=True) -> DailyNewspaper | None`
— **never raises**. Degradation ladder:

| Level | Condition | Behavior |
| :-- | :-- | :-- |
| 0 | All sources + distillation succeed | Full row stored, all themes filled |
| 1 | Some sources fail (`[ERROR]` content) | Distill the survivors; failed themes → `None`; warnings record which sources died |
| 1b | Distillation fails, sources stored | Row persisted with all-`None` digest + `distillation_failed` warning; the **next** call re-distills from `payload` and upserts — $0.005, no new searches |
| 2 | Query-gen dies / all sources fail | Nothing persisted, returns `None`; the simulation runs on the existing news+sentiment path with `newspaper_digest: null` |
| 2b | DB write fails after a successful create | The in-memory paper is still returned (today's run keeps what it paid for); the write failure is logged and the retry cron may recreate the row |

`create_if_missing=False` is the read-only mode (past dates, `report --simulate`).

## 6. Simulation integration (the version bump)

- `SimulationContext` += `newspaper_digest: dict[str, str | None] | None = None`.
  `build_simulation_context(snapshot, newspaper_digest=None)`; when `None`, a context warning
  ("No newspaper digest available…") is threaded to the persisted result like the other
  degraded-context disclosures.
- `FinancialSimulationChain.run(snapshot, newspaper_digest=None)` passes it through.
- **Slices:** `FinancialPersonalityAgent` replaces the full digest in its serialized context
  with `newspaper_sections` — only the themes in `PERSONALITY_NEWSPAPER_SECTIONS[type]`, only
  non-null. The full `newspaper_digest` key is removed from the personality payload so
  differential exposure is real. Scenario / MM / GT agents serialize the full context and see
  everything.
- Section map (stated behavioral property):
  fomo_trader → social_pulse, market_analysis · methodical_investor → macro_economic,
  technical_trading, market_analysis · whale_accumulator → macro_economic,
  regulatory_political · cautious_investor → regulatory_political, macro_economic,
  geopolitical_global · speculator → technical_trading, market_analysis · panic_seller →
  social_pulse, regulatory_political, geopolitical_global.
- Prompts: preamble documents `newspaper_sections` + null semantics; each archetype's
  WHAT YOU WATCH names its sections; scenario/MM/GT prompt input docs gain the
  `newspaper_digest` line. **`SIMULATION_ENGINE_VERSION = "phase3c-newspaper"`.**

## 7. CLI, daily run, cron

- `main.py newspaper` subcommand (**added to the `parse_args` whitelist** — the silent-rewrite
  trap): `--symbol`, `--date` (default today), `--no-create`. Prints digest, source health,
  warnings.
- `handle_simulation_command`: before the chain — `get_or_create_daily_newspaper(...,
  create_if_missing=(args.date == today))`; digest flows into the chain.
- `scripts/daily_run.py`: explicit `{symbol}:paper` step *before* the simulation step
  (warn-and-continue; statuses ok/skipped/failed like `:engine`), `--no-newspaper` flag,
  `ESTIMATED_USD_PER_PAPER = 0.08` in the dry-run estimate. Both existing scheduled tasks
  (18:05 `KZAI-DailySim`, 21:00 `KZAI-DailySim-Retry`) pick the step up automatically —
  cache-first makes the retry read the 18:05 paper instead of paying twice.
- `ai/chains/daily_report_chain.py` simulate branch: read-only fetch (never creates — a report
  rerun must not silently spend search money).

## 8. Cost

| Item | Cost |
| :-- | :-- |
| Query gen (1 mini call) + distillation (1 mini call) | ~$0.01 |
| 6 searches (Tavily / Groq / OpenAI web / Sonar / xAI ×2) | ~$0.05–0.09 |
| **Per day, one symbol** | **~$0.06–0.10** → ~$2–3/month on top of ~$1.2/month |

Within the §4 $5/month ceiling. Browsing stored papers is $0. The digest adds ≤ ~3k chars to
each of the 9 chain calls (mini-class input pricing — cents/month).

## 9. Tests

- `tests/unit_tests/crypto_service_tests/test_newspaper_digest_service.py` — mocked LLM (JSON →
  schema; error → `ExternalAPIError`).
- `tests/unit_tests/chains/test_daily_newspaper_chain.py` — mocked store + agent + service:
  cache hit (no agent call), create+persist, agent failure → `None` + nothing persisted,
  distill failure → row with warning, re-distill heal from stored payload, all-sources-failed →
  `None`, `create_if_missing=False` never calls the agent.
- `tests/unit_tests/simulation/` — slice injection (capture the prompt at the service mock:
  right sections in, full digest out), context builder with/without digest (warning threading).
- `tests/unit_tests/simulation/agents/test_prompt_contents.py` — preamble/watch-list additions.
- `tests/unit_tests/db_tests/test_newspaper_repository.py` — real Supabase round-trip
  (`T…USDT` symbol, cleanup in finally), upsert-overwrites semantics (per-day table, unlike
  `simulation_runs`).
- `tests/unit_tests/db_tests/test_db_schema.py` — expected-table set += `daily_newspapers`.

## 10. Explicitly out of scope

- A Streamlit "Daily Newspaper" page ($0 reader) — natural follow-up, not needed for the data
  to start accruing.
- Feeding the digest to the engine mapper's `engine-map` CLI path (it builds a snapshot without
  prediction today; the daily `engine-forecast` path inherits the digest automatically through
  `SimulationContext`).
- Per-archetype *weighting* of sections (a section is in or out; intensity stays in the
  sensitivity traits).

---

*For informational purposes only. Not financial advice.*
