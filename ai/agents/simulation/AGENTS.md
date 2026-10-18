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
  mints the config for `openai:gpt-5-mini`, `openai:gpt-5-nano` and
  `anthropic:claude-haiku-5-5`. gpt-5 runs at `reasoning_effort="low"` — measured 2026-09-17,
  `minimal` returns valid JSON and the wrong trigger 5 times in 8. Haiku runs at effort `low`
  with twice the token cap (thinking shares it) and is parsed from text. Groq was removed on
  2026-10-08; a stored row that still names it (btc-v1) is a flagged HOLD, never a crash.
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

## Judgement mode (plan 019 stage 3)
- `PersonaAgent(persona, system_prompt=..., judgement=True)` runs the six-layer stack from the
  person's home folder (`ai/prompts/simulation/persona_stack.py`) with the `decide` task and
  the ten-block user message (`build_decide_user_prompt`). The service is
  `PersonaDecideService`; the answer carries `evidence`, `read`, `conviction`,
  optional `standing_orders`, `post`, `dms` — never a size: `conviction` picks the percent
  from `me.sizes`, the person's own table.
- **The validator decides whether the answer counts** (`decision_validator.py`): every quote
  must be in the page or post it names, every value in the field it names. An ungrounded
  answer gets exactly one repair turn (`build_repair_prompt`) and is then a flagged HOLD with
  `fallback_reason = "ungrounded: ..."` and `grounding_ok = False`. Form is forgiven (a number
  under `quote`, a block as source, an elided quote); substance is not.
- `trigger` is `"judgement"` for these rows; the checklist audit compares them on the action
  alone (rule-reproducibility). People without a `sizes` table (`btc-v1`) keep the checklist.

## Tools (plan 019 stage 4)
- `persona_tools.py`: `read_section`, `price_history`, `my_history`, `read_feed`, `web_search`,
  all read-only, all over a `ToolSnapshot` the chain loads before any model turn — no
  database session and no network call inside the loop except `web_search` on a **live** run.
  Budgets come from the person's yaml `tools` block; `MAX_TOOL_CALLS` (4) caps the loop
  and `SearchBudget` (25/day) caps the crowd. Over budget is a refusal string, never a raise.
- **Each person has one fixed search source (Treg stage 3).** `tools.web_search.provider`
  (tavily | tinyfish | keenable | exa | perplexity, default tavily) is tried first, then
  `WebSearchBudget.ladder()` adds Tavily, TinyFish, Keenable without repeats; `make_searcher`
  runs them through `first_usable` (one result dated in the week up to the close). The tool
  row stores the serving `provider` and the real `cost_usd` (Treg's charge; Tavily is $0 on
  our free plan). Never draw the source per call: a fixed source keeps its effect measurable.
  A source with no date filter (`WINDOW_ONLY_PROVIDERS`, today Perplexity) keeps only the
  results dated inside the week up to the close; the close filter still drops later ones.
- **A replay never searches.** `web_search` on a replay re-reads the live day's stored
  results (`persona_tool_calls`, by query) and says "unavailable" for anything else;
  results published after the day's close are dropped on a live run too. The loop runs
  inside `PersonaDecideService.execute` through `IChatCompletionModel.create_tool_turn`;
  a tool result joins the `tool_results` block, so a quote from it is checkable evidence.

## Memory (plan 019 stage 6)
- `my_experience` in the decide input is computed by `core/crowd/experience.py` from the
  person's own `persona_days` rows; the validator accepts it as an evidence source
  (`my_experience`, quoted verbatim). `# My beliefs` is a stack layer from `persona_beliefs`
  (the Sunday `reflect` task, `PersonaReflectService`). Both are words the person reads; the
  caps and sizes the agent is held to come from the yaml and `personal_spec`, never from them.

## Talking and attention (plan 019 stage 5)
- The agent is unchanged: a decision may carry a `post` (reaches followers) and `dms` (reach
  the named friends only); the chain turns them into `persona_messages` rows
  (`core/crowd/messages.py`) and shows a Round B person Round A's words in the `feed`
  block, which `read_feed` also serves. Whether a person is asked at all is the seeded
  attention draw (`core/crowd/attention.py`) — an asleep person has no agent call.

## Rules
1. **No language model votes on the verdict.** The verdict, the market-maker book and
   the payoff matrix are computed in `core/crowd/aggregate.py` from ledgered orders.
2. **All prompts come from `ai/prompts/simulation/persona_prompts.py`.** Never inline
   prompt strings in the agent.
3. **A fallback is flagged, never swallowed.** The stored `persona_days` row must let a
   reader tell "this person chose HOLD" from "this person never answered".
4. **Statistics are nullable, never invented.** `unrealized_pnl_pct` and `avg_entry`
   stay `None` while the person holds nothing.
