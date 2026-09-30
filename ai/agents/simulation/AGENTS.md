# ai/agents/simulation — The Crowd's Persona Agent

## Purpose
One file: `persona_agent.py`, the per-person agent of the ledgered crowd (plan 015).
The six-archetype agents that used to live here (scenario oracle, six personality
agents, population math, LLM market maker, LLM game theorist, report agent) were
deleted on 2026-09-18 (plan 016 stage 2). Their behaviour is documented in the
post-mortem paper under `docs/paper/` and in git history (last commit carrying them:
`1d08b02`). Do not re-create them here.

## What `PersonaAgent` does
- **One agent per persona, one service instance per agent.** Token usage is read off
  the service after the call; a shared client would race across 36 concurrent calls.
  Agents are closed (`aclose`) at the end of the day.
- **The model is a persona column, not a config constant.** `AI_SETTINGS.persona_config(model_key)`
  mints the config for `openai:gpt-5-mini`, `openai:gpt-5-nano`, `groq:openai/gpt-oss-120b`,
  `groq:openai/gpt-oss-20b`. gpt-5 runs at `reasoning_effort="low"` — measured 2026-09-17,
  `minimal` returns valid JSON and the wrong trigger 5 times in 8. gpt-oss-20b is parsed
  from text (Groq's JSON validator, not the model, rejected valid answers).
- **The agent returns a decision and never raises.** A failed call is a HOLD with
  `is_fallback=True` and `fallback_reason`, stored as such. The ledger
  (`core/crowd/ledger.py`) turns the decision into an order under the archetype cap;
  the agent never touches money.
- **Input contract is fixed and hashed.** Seven blocks in order
  (`me, market, sentiment, my_pages, social, wallet, my_journal`, see
  `ai/prompts/simulation/persona_prompts.py`); `input_hash` is stored per call so a
  day can be replayed and diffed.
- **Triggers are ordered and named.** The prompt lists triggers in priority order; the
  persona must name the trigger it acted on or return `"none"`. The conflict case
  (underwater on a down day while trader sentiment is still positive) is what forced
  the ordering — keep a conflict example in every archetype's examples.
- **A person's own thresholds ride in `me` (plan 018, FOMO first).** `chase_sentiment`,
  `chase_min_move_pct`, `take_profit_pct`, `max_buy_pct` are drawn per member at build
  time and stored in `persona.traits`; the ledger enforces `max_buy_pct` through
  `personal_spec`. A trade decision the ledger cannot fill (under $5, nothing to trade)
  is a HOLD order plus a run warning — never a silent HOLD.

## Rules
1. **No language model votes on the verdict.** The verdict, the market-maker book and
   the payoff matrix are computed in `core/crowd/aggregate.py` from ledgered orders.
2. **All prompts come from `ai/prompts/simulation/persona_prompts.py`.** Never inline
   prompt strings in the agent.
3. **A fallback is flagged, never swallowed.** The stored `persona_days` row must let a
   reader tell "this person chose HOLD" from "this person never answered".
4. **Statistics are nullable, never invented.** `unrealized_pnl_pct` and `avg_entry`
   stay `None` while the person holds nothing.
