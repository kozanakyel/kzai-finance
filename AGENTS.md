# Repo Guide

## Purpose
- `core/` — domain models, interfaces, enums, exceptions, settings, and `core/analytics` (stylized-facts statistics). No external deps beyond pydantic.
- `infra/` — DB persistence, LLM adapters, external APIs (Treg, Tavily, yfinance, CCXT), price providers, mail.
- `ai/` — `ai/society` and `ai/crowd` (the two crowd layers, below; prices, newspaper and sentiment in `ai/market/news`), model settings (`config/`), the scorers (`evaluation/`) and the persona texts (`prompts/simulation/personas/`).
- `tests/` — async pytest coverage with cost-tiered fixtures (`free` runs by default; `--run-net`, `--run-db`, `--run-cost` opt in).
- `docs/paper/` — the post-mortem papers (v1 at the top level, v2 in `docs/paper/v2/`), Typst sources and figures.

**Documentation is the root `README.md` only** (diagrams first, little text) plus this file. There are no plan or note files: a plan lives in its pull request, and the code and its docstrings are the truth after merge. Do not add prose documents under `docs/`.

## Layer Dependency Direction
```text
ai/     ->  core/ + infra/
infra/  ->  core/ only
core/   ->  nothing (no cross-layer imports)
```
This is the single non-negotiable structural invariant. `core/` never imports from `infra/` or `ai/`.

## Society and arena
```text
core/society/  people: ties, attention draw, words, memory, Person, belief roll-up   (pure, no money)
core/crowd/      the BTC arena: wallets, ledger, reflexes, verdict                     -> core/society
ai/society/    folders, prompt stack, number grounding, talk/reflect                 -> core/society
ai/crowd/        the daily chain, decide, tools, population rows, note                 -> core/* + ai/society
ai/market/news/   prices, the daily newspaper, sentiment                                -> core/* + infra
```
The society layer never imports an arena. An arena gives people a stake, says what alarms them (`core/crowd/attention.py`) and turns their decisions into ledgered orders. `Persona` (`core/crowd`) extends `Person` with the BTC stake (symbol, archetype, reads, wallet); `PersonaSpec` stays in `core/crowd`, and `persona.yaml` may nest that stake under `arena: btc:`. `core/crowd/aggregate.py::belief_balance` passes equity and cash to `core/society/aggregate.py::belief_balance`.

## The Product
- **Inputs:** prices (`yfinance` first, then the Treg rungs `treg_tiingo` and `treg_twelvedata`; `settings.price_provider_order`) → the daily multi-source **newspaper** (`NewspaperAgent` → distilled digest, persisted in `daily_newspapers`, created forward-only by the daily cron for the day that just closed — the run is at 03:17 Istanbul, after the 00:00 UTC daily close, `core/crowd/calendar.py` — and read-only everywhere else) → sentiment.
- **The crowd:** named personas with wallets read their own slice of the paper, each returns one order, `core/crowd/` applies it and computes the verdict, the market-maker book and the payoff matrix; the analyst note explains the numbers afterwards. Stored append-only in `crowd_runs` / `persona_days`.
- **Surfaces:** the read-only API (`api/`, shaping and use-cases in `api/queries.py`), which the kzai.org site reads, and the daily result email.

The CLI (`main.py`) exposes `crowd`, `crowd-day`, `crowd-evaluate`, `personas-sync`, `personas-show`, `personas-onboard`, `newspaper`, `metrics` and `evaluate` subcommands; run `python main.py <cmd> --help` for current flags. Do not restate flag lists here — they live in the argparse definition. A missing subcommand prints the help and exits 2; nothing is rewritten silently.

## Cross-Cutting Rules
1. **Never hold a DB session open during an LLM call.** Close the UoW context first, then call the LLM — DB connections must not idle across network latency.
2. **Binance and CCXT clients are sync.** Always wrap their calls in `asyncio.to_thread()` so the event loop is not blocked.
3. **Cache-first.** Agents check the DB before calling external APIs; only missing dates trigger fetches.
4. **`AI_SETTINGS` is the single source of truth for models.** Never hardcode a model name in an agent or service — read it from `AI_SETTINGS.*_CONFIG`.
5. **Upsert only.** All DB writes use `ON CONFLICT DO UPDATE`; never plain `INSERT` — pipelines re-run over overlapping dates.
6. **Agents never raise.** Catch all exceptions, log a warning, return a valid fallback model. Simulation agents always return their schema type even on total LLM failure.
7. **Pydantic for all schemas.** Response models, DTOs, and payload contracts are `BaseModel` classes, never dataclasses or raw dicts.
8. **Prompts live with their layer.** The society stack and word tasks in `ai/society/stack.py`; the BTC decide input, checklist prompts and analyst prompt in `ai/crowd/`; the newspaper prompts in `ai/market/news/`; the persona texts in `ai/prompts/simulation/personas/`. Never inline prompt strings in an agent or service.
9. **AI services expose one method: `execute(prompt: str)`.** The `prompt` is always a `json.dumps({...}, ensure_ascii=False)` string; the `execute()` docstring defines the expected JSON input schema.
10. **`ensure_ascii=False` everywhere.** Every `json.dumps()` producing an LLM prompt or payload must set it, or non-ASCII market/news text corrupts.
11. **`core/crowd/` and `core/society/` make zero LLM calls.** The ledger, the aggregation, the market-maker book and the payoff matrix are pure math — adding a model call there is a design violation.
12. **`IFinancialDataProvider` hides provider formats.** All providers accept Binance-format symbols; internal `normalize_symbol()` converts. Callers never see provider-specific formats. Treg-served providers share their integrity rules in `infra/services/providers/treg_prices.py`.
13. **Statistics are nullable, never invented.** `core/analytics` returns `None` for any metric its window is too short to support and records it in `skipped_metrics`. Do not substitute a default; downstream code must render `n/a`.
14. **One implementation of `stylized_facts_distance`.** It is the `metrics` drift score. Change it in `core/analytics/stylized_facts.py` only.
15. **The ledgered crowd is the only daily pipeline.** `ai/crowd/chain.py` runs the named personas with wallets (`personas`, `crowd_runs`, `persona_days`); every order is applied by `core/crowd/ledger.py`, aggregation, the market-maker book and the payoff matrix are computed in `core/crowd/aggregate.py`, and **no language model votes on the verdict**. The retired six-archetype chain left only its `simulation_runs` rows, record, repository and the `evaluate` scorer. `crowd_runs` / `persona_days` are append-only; a persona's current state is its latest `persona_days` row. Runs carry `mode` = `live` | `replay` (a replay re-reads the paper stored on that day, never searches).
16. **`ai/engine/` and the XGBoost model no longer exist.** Historical rows they wrote (`engine-numeric-*`, `ml_prediction` echoes, `calibration_runs`) are retained and still scored on their own segments — append-only logs are never rewritten.
17. **LangSmith spans form one tree per symbol-day.** `scripts/daily_run.py::run_symbol_one` is the root (`daily_run`); steps, `crowd_day`, each `persona <code>` and `analyst_note` hang under it, and every `llm` span calls `infra/libs/tracing.py::report_llm_usage` so tokens and cost show per call. New entry points get `@traceable` with `process_inputs=drop_store`; free-tier tests run with tracing disabled (`tests/conftest.py`).

## Crowd Invariants
- **Every run is audited.** `ai/evaluation/checklist_audit.py` checks each decision against a frozen rule table on the exact input and counts who could buy or sell at all; the chain upserts it to `crowd_run_audits` after the run is stored, and the mail and API print `CrowdRunAudit.summary()` beside the head count. A failed audit never sinks a run (`scripts/backfill_crowd_run_audits.py` fills gaps). Rule versions are frozen: add one, never edit one.
- **No language model votes on the verdict.** The verdict is `core/crowd/aggregate.py::verdict_from_flow` over ledgered orders; the analyst note explains it afterwards and never feeds back.
- **Belief is reported beside the verdict, never in it.** Every judging person returns a `read` whatever their wallet; `core/crowd/aggregate.py::belief_balance` rolls it into `belief_balance` / `pent_up_buy_usd` / `pent_up_sell_usd` on the run. A bullish crowd with a bearish verdict is a finding, not a bug.
- **Evidence or HOLD.** A judgement answer whose quotes are not in the person's pages or whose numbers are not in their input is repaired once, then recorded as a flagged HOLD (`grounding_ok = False`). The validator is `ai/crowd/validator.py` (numbers in words: `ai/society/grounding.py`); its leniency is on form, never on substance.
- **Every order passes the ledger.** `core/crowd/ledger.py` applies archetype caps, fees and state updates; an agent returns a decision, never money.
- **Reflexes run before anyone is asked.** `core/crowd/reflexes.py` evaluates each person's own stop, target, rebalancing band and DCA schedule on the marked wallet; the first that applies is the day's order (`order_source` = `reflex` / `schedule`), the model is not called, and an exit re-arms only after P&L crosses back over its level. `core/crowd/income.py` adds scheduled deposits first; they are disclosed (`deposits_usd`) and never counted as flow or P&L. The payoff matrix reads these same standing orders per person.
- **Words travel along edges; money never does.** A post reaches the people who follow its author, a DM its named friend, a group message the group — next day, or the same day from Round A to Round B (`core/society/messages.py`). Who looks today is a seeded draw (`core/society/attention.py`, alarmed by `core/crowd/attention.py`); an asleep person is a HOLD with `order_source="asleep"`, no call, and is counted in `heads_asleep`, never hidden. The evening group round (`PersonaTalkService`) produces `persona_messages` rows only — it cannot place an order.
- **Memory is facts first, beliefs second, and neither touches the ledger.** `core/crowd/experience.py` computes a person's `my_experience` from their own stored rows (numbers only from the ledger; no history = `null`). Sunday's `reflect` writes one to three beliefs, each kept only if it names one of those facts verbatim (`core/society/memory.py::beliefs_grounded`); they go to `persona_beliefs` (append-only) and into the prompt stack's beliefs layer. Caps, sizes and reflexes come from the yaml and the archetype spec — a belief can never change them.
- **Nullable statistics stay `None`.** `unrealized_pnl_pct`, `capital_herding`, correlations below 3 days — render `n/a`, never 0.

## Process
- New crowd behaviour: spec in `core/society/` (people) or `core/crowd/` (money) first, pure, then the prompt, then the agent; the daily numbers must never depend on a model call succeeding.
- **A person is a folder.** `ai/prompts/simulation/personas/<population>/<CODE>/` holds `persona.yaml`, `card.md`, `voice.md`; `main.py personas-sync --apply` upserts it into `personas`. Change a person by editing the folder in a reviewed diff, never by writing the row. `crowd-v1` folders must stay equal to what `build_population` mints; `crowd-v2` is the 38-person folder-minted population.
- Symbols are always Binance style (`BTCUSDT`); convert with `utils/symbols.py`.
- Keys are read only through `core/config/settings.py`; never print, log or commit one.

## Cloud Sessions (Claude Code on the web)
- The container has **HTTPS egress only**: no TCP to Supabase (ports 5432/6543 time out). Binance is geo-blocked there.
- `.claude/hooks/session-start.sh` starts a local PostgreSQL 16 + pgvector on port 5433 (`kzai_test`), runs `alembic upgrade head` on it and exports `SUPABASE_CONNECTION_STRING` to it. Tests (`--run-db`) and alembic experiments run against that.
- Production data is **read** through the Supabase MCP (`execute_sql`, `list_tables`) or the Management API, never asyncpg. The daily pipeline is never launched from a cloud session.
- Production migrations go through `scripts/alembic_via_https.py` (alembic offline SQL over HTTPS; dry run by default, `--apply` to execute; DDL only). Backfills that need asyncpg use `scripts/crowd_mirror_via_https.py` (`pull` the crowd tables into the local DB, run locally, `push-audits --apply` back; only `crowd_run_audits` is ever written on production).
- The environment's setup script (not in the repo) installs pip requirements and `postgresql-16-pgvector`; the hook does the rest and is idempotent.

*For informational purposes only. Not financial advice.*
