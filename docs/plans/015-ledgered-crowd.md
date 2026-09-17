# Plan 015 — The ledgered crowd (part two)

**Status:** implemented 2026-09-17 on the `dev` working tree, migration `20260917_0009` applied, replay of 2026-08-15 → 09-16 run on population `btc-v1`. Not committed. Results are in the session artifact *Twenty-One Verdicts*, part four.
**Supersedes the daily six-archetype run.** On 2026-09-17 the owner retired the old
chain from the daily pipeline: `scripts/daily_run.py` now runs paper → crowd only.
`main.py simulation`, `evaluate`, `weekly-report` and the `simulation_runs` record
remain in the codebase for history and by-hand use; nothing writes to them on a schedule.

## Why

The second observation window (21 runs, 2026-08-15 → 09-15) reproduced the v1 failure
in a new shape: the final verdict was a deterministic function of "did the crowd sell
today?" because the market maker and game theorist read the population and then
outvoted it (0.60 vs 0.40). Eighteen of 21 short-term verdicts were bullish through a
+20% month; 16 of 126 archetype decisions were BUYs; the whale bought once. The audit
is in the session artifact *Twenty-One Verdicts* and summarised in
`docs/notes/` when it is written up.

The structural cause is that nothing in the chain has state or money. Six prompts
answer a question every day; nobody holds a position overnight, nobody has a P&L,
nobody's order moves anything. An ensemble of prompts converges on the prompts.

## What changes

1. **People, not archetypes.** 36 named personas generated from the six archetype
   templates. Head count follows `population_share`, wallet totals follow
   `capital_share`, wealth inside a cohort is lognormal. Each persona carries traits
   (loss tolerance, patience, leverage, reading depth, backstory) and a model.
2. **A ledger.** Every persona has cash and BTC. The LLM returns an order
   (`BUY x% of cash` / `SELL y% of holdings` / `HOLD`); the ledger applies it at the
   day's close, marks the wallet to the next real close, and derives unrealized P&L,
   drawdown, losing streak, regret flag and mood. All of that is arithmetic in
   `core/crowd/ledger.py`; a stored day replays at $0.
3. **A fixed input contract.** Each persona call receives the same seven blocks in the
   same order: `me` (code, backstory, traits, cooling-off), market snapshot, sentiment,
   *my pages* (newspaper slice at this person's reading depth), social signals (whale
   alert, retail chatter — both switchable per persona), wallet, journal (the person's
   own last five lines). Nothing else. `input_hash` is stored per call.
4. **Ordered triggers with caps.** Each archetype prompt lists triggers in priority
   order, a size cap, and three worked examples (buy / sell / hold) with wallet
   states. HOLD is the default; the model must name the trigger it acted on. The
   evaluator checks numeric triggers against the input after the fact.
5. **Money flows replace the vote.** Net order flow in dollars (by heads and by
   capital), a computed market-maker book that takes the other side and is marked
   daily, and a computed payoff matrix (forced flow at ±3% / ±5% from the personas'
   own rules). The verdict is `neutral` unless net flow clears a margin of crowd
   equity. No LLM votes. One *analyst* call (gpt-5-mini, medium effort) writes the
   day's note from the computed numbers only and is stored in the run's payload;
   it explains and may not forecast or invent a figure (`crowd_analyst_prompt.py`).
6. **Model as a variable.** Personas are stratified across a pool
   (`gpt-5-mini` low effort, `gpt-5-nano` low effort, `gpt-oss-120b`, `gpt-oss-20b`)
   so per-model behaviour can be grouped. Measured 2026-09-17: all four return
   correct JSON and the mechanically-correct trigger 8/8 on real days once triggers
   are ordered; `nano` at *minimal* effort and `qwen3.8` do not. Llama 3.x on Groq
   was retired for non-enterprise accounts on 2026-08-16.
7. **Newspaper reroute.** `social_pulse` → Tavily (topic general, one-day range,
   x.com / reddit / stocktwits domains); `technical_trading` → Groq Compound. xAI has
   returned 403 (spending limit) since 2026-08-28 and every paper since has stored
   4 of 6 sections.

## Schema (migration `20260917_0009_ledgered_crowd`)

| Table | Shape | Purpose |
| :--- | :--- | :--- |
| `personas` | PK `(population_id, persona_code)` | who exists: archetype, model, traits, reading map, initial cash, social visibility |
| `crowd_runs` | append-only, UUID PK | one row per (population, symbol, day, run): flows, herding, MM book, payoff matrix, verdict, cost, payload |
| `persona_days` | append-only, UUID PK, FK → `crowd_runs` | one row per persona per run: state before, input hash, decision, order, state after, model, tokens, cost |

A persona's current state is its latest `persona_days` row. Runs carry `mode`:
`live` (today, paper created by the daily cron) or `replay` (a past day re-run from the
paper that was stored on that day — no search happens, so no hindsight enters; the
LLMs' training cutoffs predate the window). Replay rows are never scored as live.

Honesty rules carried over unchanged: append-only verdicts, nullable statistics, hit
rates with denominators, no backfilled searches.

## Scoring

Primary: cohort P&L marked to real closes; market-maker book P&L against the crowd
and against the market; crowd activity (gross flow / equity) against realized
|return|; crowd-implied move against the real move. Secondary: verdict direction at
±1%, printed with its denominator and spread like everything else.

## Out of scope for this plan

Closed-loop pricing (the crowd's flow moving the price it sees tomorrow), the
Streamlit pages, on-chain cohort fractions, and the part-three commander.

## Files

- `core/domain/crowd.py` — Persona, PersonaState, PersonaOrder, PersonaDayRecord, CrowdRunRecord
- `core/crowd/ledger.py`, `core/crowd/aggregate.py` — pure math
- `ai/config/crowd_config.py` — archetype templates, trigger specs, reading depths, model pool assignment
- `ai/prompts/simulation/persona_prompts.py` — six templates + input builder
- `ai/services/simulation/persona_decision_service.py`
- `ai/agents/simulation/persona_agent.py`, `ai/services/crowd/population_builder.py`
- `ai/chains/crowd_simulation_chain.py`
- `ai/evaluation/crowd_record.py`
- `infra/db/models.py`, `repositories.py`, `mappers/crowd_mapper.py`, `uow.py`, `store.py`
- `alembic/versions/20260917_0009_ledgered_crowd.py`
- `main.py` — `crowd`, `crowd-evaluate`
- `tests/unit_tests/crowd/`, `tests/unit_tests/db_tests/test_crowd_repositories.py`

*For informational purposes only. Not financial advice.*
