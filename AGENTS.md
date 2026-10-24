# Repo Guide

## Purpose
- `core/` — domain models, interfaces, enums, exceptions, settings, and `core/analytics` (stylized-facts statistics). No external deps beyond pydantic.
- `infra/` — DB persistence, LLM adapters, external APIs (Binance/yfinance/CCXT/Tavily/BrightData), report renderers, price providers.
- `ai/` — `ai/society` and `ai/btc` (the two crowd layers, below; prices, newspaper and sentiment in `ai/btc/news`), model settings (`config/`), the scorers (`evaluation/`) and the persona texts (`prompts/simulation/personas/`).
- `tests/` — async pytest coverage with cost-tiered fixtures.
- `docs/` — `ARCHITECTURE.md`, `CLOUD_SESSIONS.md`, numbered step-plans under `docs/plans/` (`NNN-kebab-title.md`, opening with a `**Status:**` line), research notes under `docs/notes/`, and the post-mortem papers under `docs/paper/` (v1 at the top level, v2 in `docs/paper/v2/`).

## Layer Dependency Direction
```text
ai/     ->  core/ + infra/
infra/  ->  core/ only
core/   ->  nothing (no cross-layer imports)
```
This is the single non-negotiable structural invariant. `core/` never imports from `infra/` or `ai/`.

## Society and arena
```text
core/society/  people: ties, attention draw, words, memory           (pure, no money)
               + Person (no stake), aggregate.py: belief roll-up (plan 020)
core/btc/      the BTC arena: wallets, ledger, reflexes, verdict     -> core/society
ai/society/    folders, prompt stack, number grounding, talk/reflect -> core/society
ai/btc/        the daily chain, decide, tools, population rows, note -> core/* + ai/society
ai/btc/news/   prices, the daily newspaper, sentiment                -> core/* + infra
```
The society layer never imports an arena. An arena gives people a stake, says what alarms them (`core/btc/attention.py`) and turns their decisions into ledgered orders. `Persona` (`core/btc`) extends `Person` with the BTC stake (symbol, archetype, reads, wallet); `PersonaSpec` stays in `core/btc`, and `persona.yaml` may nest that stake under `arena: btc:`. `core/btc/aggregate.py::belief_balance` passes equity and cash to `core/society/aggregate.py::belief_balance`.

## The Product (since plan 015)
- **Inputs:** prices → the daily multi-source **newspaper** (`NewspaperAgent` → distilled digest, persisted in `daily_newspapers`, created forward-only by the daily cron for the day that just closed — the run is at 03:17 Istanbul, after the 00:00 UTC daily close, `core/btc/calendar.py` — and read-only everywhere else) → sentiment.
- **The crowd:** 36 named personas with wallets read their own slice of the paper, each returns one order, `core/btc/` applies it and computes the verdict, the market-maker book and the payoff matrix; the analyst note explains the numbers afterwards. Stored append-only in `crowd_runs` / `persona_days`.
- **Surfaces:** the read-only API (`api/`, shaping and use-cases in `api/queries.py`), which the kzai.org site reads, and the daily result email. The six-archetype chain and its report/PDF pipeline were removed on 2026-09-18; the Streamlit app was removed on 2026-10-07 (the site replaced it).

The CLI (`main.py`) exposes `crowd`, `crowd-day`, `crowd-evaluate`, `personas-sync`, `personas-show`, `personas-onboard`, `newspaper`, `metrics` and `evaluate` subcommands; run `python main.py <cmd> --help` for current flags. Do not restate flag lists here — they live in the argparse definition. A missing subcommand prints the help and exits 2; nothing is rewritten silently.

## Cross-Cutting Rules
1. **Never hold a DB session open during an LLM call.** Close the UoW context first, then call the LLM — DB connections must not idle across network latency.
2. **Binance and CCXT clients are sync.** Always wrap their calls in `asyncio.to_thread()` so the event loop is not blocked.
3. **Cache-first.** Agents check the DB before calling external APIs; only missing dates trigger fetches.
4. **`AI_SETTINGS` is the single source of truth for models.** Never hardcode a model name in an agent or service — read it from `AI_SETTINGS.*_CONFIG`.
5. **Upsert only.** All DB writes use `ON CONFLICT DO UPDATE`; never plain `INSERT` — pipelines re-run over overlapping dates.
6. **Agents never raise.** Catch all exceptions, log a warning, return a valid fallback model. Simulation agents always return their schema type even on total LLM failure.
7. **Pydantic for all schemas.** Response models, DTOs, and payload contracts are `BaseModel` classes, never dataclasses or raw dicts.
8. **Prompts live with their layer.** The society stack and word tasks in `ai/society/stack.py`; the BTC decide input, checklist prompts and analyst prompt in `ai/btc/`; the newspaper prompts in `ai/btc/news/`; the persona texts in `ai/prompts/simulation/personas/`. Never inline prompt strings in an agent or service.
9. **AI services expose one method: `execute(prompt: str)`.** The `prompt` is always a `json.dumps({...}, ensure_ascii=False)` string; the `execute()` docstring defines the expected JSON input schema.
10. **`ensure_ascii=False` everywhere.** Every `json.dumps()` producing an LLM prompt or payload must set it, or non-ASCII market/news text corrupts.
11. **`core/btc/` and `core/society/` make zero LLM calls.** The ledger, the aggregation, the market-maker book and the payoff matrix are pure math — adding a model call there is a design violation.
12. **`IFinancialDataProvider` hides provider formats.** All providers accept Binance-format symbols; internal `normalize_symbol()` converts. Callers never see provider-specific formats.
13. **Statistics are nullable, never invented.** `core/analytics` returns `None` for any metric its window is too short to support and records it in `skipped_metrics`. Do not substitute a default; downstream code must render `n/a`.
14. **One implementation of `stylized_facts_distance`.** It is the `metrics` drift score. Change it in `core/analytics/stylized_facts.py` only — see `docs/plans/001-stylized-facts-foundation.md`.
15. **The ledgered crowd (plan 015) is the daily pipeline since 2026-09-17; the six-archetype chain was deleted on 2026-09-18 (plan 016 stage 2) — only its `simulation_runs` rows, record, repository and `evaluate` scorer remain.** `ai/btc/chain.py` runs 36 named personas with wallets (`personas`, `crowd_runs`, `persona_days`); every order is applied by `core/btc/ledger.py`, aggregation, the market-maker book and the payoff matrix are computed in `core/btc/aggregate.py`, and **no language model votes on the verdict**. `crowd_runs` / `persona_days` are append-only like `simulation_runs`; a persona's current state is its latest `persona_days` row. Runs carry `mode` = `live` | `replay` (a replay re-reads the paper stored on that day, never searches). See `docs/plans/015-ledgered-crowd.md`.
16. **`ai/engine/` and the XGBoost model no longer exist.** The numeric population engine (M2), the GA calibrator (M3), the parameter mapper, the daily numeric forecast, and the XGBoost prediction pipeline were all removed 2026-08-15 after the measured audit (`docs/notes/2026-08-14-reality-audit.md`). Historical rows they wrote (`engine-numeric-*`, `ml_prediction` echoes, `calibration_runs`) are retained and still scored on their own segments — append-only logs are never rewritten.
17. **LangSmith spans form one tree per symbol-day.** `scripts/daily_run.py::run_symbol_one` is the root (`daily_run`); steps, `crowd_day`, each `persona <code>` and `analyst_note` hang under it, and every `llm` span calls `infra/libs/tracing.py::report_llm_usage` so tokens and cost show per call. New entry points get `@traceable` with `process_inputs=drop_store`; free-tier tests run with tracing disabled (`tests/conftest.py`).

## Crowd Invariants
- **Every run is audited (plan 019 stage 0).** `ai/evaluation/checklist_audit.py` checks each decision against a frozen rule table on the exact input and counts who could buy or sell at all; the chain upserts it to `crowd_run_audits` after the run is stored, and the mail and API print `CrowdRunAudit.summary()` beside the head count. A failed audit never sinks a run (`scripts/backfill_crowd_run_audits.py` fills gaps). Rule versions are frozen: add one, never edit one.
- **No language model votes on the verdict.** The verdict is `core/btc/aggregate.py::verdict_from_flow` over ledgered orders; the analyst note explains it afterwards and never feeds back.
- **Belief is reported beside the verdict, never in it (plan 019 stage 3).** Every judging person returns a `read` whatever their wallet; `core/btc/aggregate.py::belief_balance` rolls it into `belief_balance` / `pent_up_buy_usd` / `pent_up_sell_usd` on the run. A bullish crowd with a bearish verdict is a finding, not a bug.
- **Evidence or HOLD.** A judgement answer whose quotes are not in the person's pages or whose numbers are not in their input is repaired once, then recorded as a flagged HOLD (`grounding_ok = False`). The validator is `ai/btc/validator.py` (numbers in words: `ai/society/grounding.py`); its leniency is on form, never on substance.
- **Every order passes the ledger.** `core/btc/ledger.py` applies archetype caps, fees and state updates; an agent returns a decision, never money.
- **Reflexes run before anyone is asked (plan 019 stage 2).** `core/btc/reflexes.py` evaluates each person's own stop, target, rebalancing band and DCA schedule on the marked wallet; the first that applies is the day's order (`order_source` = `reflex` / `schedule`), the model is not called, and an exit re-arms only after P&L crosses back over its level. `core/btc/income.py` adds scheduled deposits first; they are disclosed (`deposits_usd`) and never counted as flow or P&L. The payoff matrix reads these same standing orders per person.
- **Words travel along edges; money never does (plan 019 stage 5).** A post reaches the people who follow its author, a DM its named friend, a group message the group — next day, or the same day from Round A to Round B (`core/society/messages.py`). Who looks today is a seeded draw (`core/society/attention.py`, alarmed by `core/btc/attention.py`); an asleep person is a HOLD with `order_source="asleep"`, no call, and is counted in `heads_asleep`, never hidden. The evening group round (`PersonaTalkService`) produces `persona_messages` rows only — it cannot place an order.
- **Memory is facts first, beliefs second, and neither touches the ledger (plan 019 stage 6).** `core/btc/experience.py` computes a person's `my_experience` from their own stored rows (numbers only from the ledger; no history = `null`). Sunday's `reflect` writes one to three beliefs, each kept only if it names one of those facts verbatim (`core/society/memory.py::beliefs_grounded`); they go to `persona_beliefs` (append-only) and into the prompt stack's beliefs layer. Caps, sizes and reflexes come from the yaml and the archetype spec — a belief can never change them.
- **Nullable statistics stay `None`.** `unrealized_pnl_pct`, `capital_herding`, correlations below 3 days — render `n/a`, never 0.

## Process
- New crowd behaviour: spec in `core/society/` (people) or `core/btc/` (money) first, pure, then the prompt, then the agent; the daily numbers must never depend on a model call succeeding.
- **A person is a folder (plan 019 stage 1).** `ai/prompts/simulation/personas/<population>/<CODE>/` holds `persona.yaml`, `card.md`, `voice.md`; `main.py personas-sync --apply` upserts it into `personas`. Change a person by editing the folder in a reviewed diff, never by writing the row. `btc-v1` folders must stay equal to what `build_population` mints; `btc-v2` is the 38-person folder-minted population.
- Symbols are always Binance style (`BTCUSDT`); convert with `utils/symbols.py`.

## Cloud Sessions (Claude Code on the web)
The container has HTTPS egress only: no TCP to Supabase. Tests and alembic run against the local PostgreSQL on port 5433 that `.claude/hooks/session-start.sh` starts; production data is read through the Supabase MCP / Management API; production migrations go through `scripts/alembic_via_https.py` (alembic offline SQL over HTTPS). Binance is geo-blocked from the container. Details, the verified API table and the setup-script split: `docs/CLOUD_SESSIONS.md`.

*For informational purposes only. Not financial advice.*
