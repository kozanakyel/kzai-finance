# AI Chains Guide

## Scope
Top-level pipeline composers that orchestrate agents and services in order.
- `daily_newspaper_chain.py` — `get_or_create_daily_newspaper(...)`: the multi-source
  paper (plan 014), cache-first and forward-only; `digest_or_none(...)` hands the
  crowd the stored digest or `None`, never a synthetic "quiet day".
- `crowd_simulation_chain.py` — `run_crowd_day(...)`: the ledgered crowd (plan 015).
  Builds the market/sentiment blocks from stored rows, calls 36 `PersonaAgent`s
  concurrently, applies every order through `core/crowd/ledger.py`, aggregates the
  verdict, market-maker book and payoff matrix in `core/crowd/aggregate.py`, then
  (`narrate=True`) adds the analyst note to the run payload and appends the row.
  After the row is stored it writes the run's checklist audit (`audit_day`, plan 019
  stage 0); `rebuild_payloads` rebuilds a stored run's inputs for the backfill.

The six-archetype chains (`crypto_analysis_chain`, `daily_report_chain`,
`financial_simulation_chain`, `weekly_report_chain`, `customer_report_chain`) were
deleted on 2026-09-18 (plan 016 stage 2). The one helper the crowd borrowed from
them now lives in `core/analytics/market_stats.py`.

## Rules
1. **Function-based chains stay functions** — do not add class wrappers.
2. **Always accept a shared `store`** and pass the same instance from `main.py`,
   `scripts/daily_run.py` or tests, so the pipeline uses one DB session, not many.
3. **Never hold a DB session open during an LLM call** — read what you need, close the
   UoW, then call the models.
4. **Model failures are non-fatal.** A persona that does not answer is a flagged HOLD;
   an analyst call that fails stores `is_fallback=True`. The day's numbers never
   depend on a model call succeeding.
5. **Append-only.** `crowd_runs` / `persona_days` are never rewritten; a day run twice
   adds rows. Replays re-read the paper stored on that day and never search.
6. **The audit follows the run, never the other way round.** `crowd_run_audits` is
   written after `append_crowd_run` succeeds and a failure there is a log warning, not a
   lost day. The audit reads the payloads the personas were given; a rebuild from stored
   rows must restore `MARKET_KEYS` / `SENTIMENT_KEYS` order (JSONB reorders keys) so its
   prompt hash equals the stored `input_hash`.
7. **Deposits, then reflexes, then the people (plan 019 stage 2).** After mark-to-market the chain adds the day's scheduled deposit (`core/crowd/income.py`), re-arms and evaluates the person's standing orders (`core/crowd/reflexes.py`); a fill is the day's order with no model call and an empty `input_hash`, and `ensure_population` syncs a population that has home folders instead of minting it from the RNG stream. `me.standing_orders` is added to the payload only for people who have them, so older populations' stored hashes still rebuild.
8. **Attention, two rounds, then the evening (plan 019 stage 5).** After the reflexes the chain draws who looks today (`core/crowd/attention.py`; asleep = HOLD, no call, `heads_asleep`), runs Round A (yaml `round: A`), builds every Round B person's `feed` from A's posts and DMs plus yesterday's `persona_messages`, runs Round B, applies the ledger, and only then the evening group round through `talk_service_factory` (module-level so hermetic tests replace it — `tests/unit_tests/crowd/conftest.py` does). Messages are appended after the run like the tool calls and the audit; a failure there is a warning. The chain never reads `persona_messages` inside a model call.
9. **Memory (plan 019 stage 6).** Before any model turn the chain reads each judging person's own rows and turns them into `my_experience` facts (`core/crowd/experience.py`) and reads their current beliefs (`fetch_latest_persona_beliefs`) into the stack's beliefs layer. On a Sunday (`day.weekday() == 6`, the day that just closed) `_reflect_round` runs the `reflect` task through `reflect_service_factory` (module-level, replaced by the crowd tests' conftest) after the ledger and before the record, so its cost is disclosed; the beliefs are appended after the run like the messages. A failed reflection keeps last week's beliefs and is a log line, never a lost day.
