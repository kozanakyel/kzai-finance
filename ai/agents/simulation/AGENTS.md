# ai/agents/simulation — Financial Market Simulation Agents

## Purpose
Multi-agent behavioral-finance simulation: six market-participant personality agents whose decisions aggregate into quantitative market pressure, then market-maker and game-theory analysis produce a `SimulationResult`.

## Execution Order (and why it is sequential)
1. `ScenarioGeneratorAgent` → `OracleScenarioSet`; scenarios are attached to the context.
2. `PopulationSimulationAgent` → `MarketPressureResult`. This step runs its six `FinancialPersonalityAgent`s **concurrently** (`asyncio.gather`) but makes **zero LLM calls of its own** — it only aggregates.
3. `MarketMakerAgent` → `MarketMakerDecision`.
4. `GameTheoristAgent` → `GameTheoryEvaluation`.
5. `SimulationReportAgent` → `SimulationResult` (zero LLM calls).

**Steps 3 and 4 are sequential and MUST NOT be parallelized:** the game theorist consumes the market maker's decision as an input. Only the personality agents inside step 2 run in parallel.

## Market Impact Formula (why it lives in the agent, not the LLM)
`market_impact = capital_share × confidence`, applied in `FinancialPersonalityAgent` *after* the LLM response is parsed. The LLM supplies `action`/`confidence`/`reasoning`; impact is computed deterministically so capital weighting can't be hallucinated. `PopulationSimulationAgent` sums these impacts into buy/sell/hold pressure.

**Do not reintroduce `population_share` into this formula.** `capital_share` is the cohort's share of *total* market capital — the shares sum to 1.0 across archetypes, so cohort size is already baked in. Multiplying by `population_share` as well squared the population weighting and penalised a cohort precisely for being small: whales (3% of participants, 35% of all capital, the archetype described as the one that *moves markets*) ranked at 6.9% of price impact, below cautious investors at 29%. In a retail-euphoria-with-whale-distribution scenario the old formula reported **bullish, strength 0.77, capital inflow +0.20** where the corrected one reports **neutral with net outflow −0.05** — i.e. it sided with the crowd and missed exactly the distribution the product exists to detect. Full decision record: [docs/plans/002-market-impact-formula.md](../../../docs/plans/002-market-impact-formula.md).

`population_share` is still a live field: it is passed to the LLM as context and narrated in the personality prompts ("25% of participants"). It is simply not an impact multiplier.

Personality profiles (population/capital shares per type) live in `ai/config/simulation_config.py` as `DEFAULT_PERSONALITY_PROFILES` — read them there, don't restate the numbers.

## Herding (added in WS4)
`PopulationSimulationAgent._compute_aggregates` reports the crowd two ways, both through
`core.analytics.herding_intensity` / `herding_direction` so there is one implementation of the
formula: **headcount** (how many archetypes lean each way, N = 6) and **capital** (the same split
weighted by `market_impact`). They are meant to disagree — five small cohorts buying while the
whale sells reads `+0.67` headcount against `−0.20` capital, and the market-maker and game-theory
prompts treat that divergence as the strongest trap signature they get. Still zero LLM calls.

Caveat to carry forward: N = 6 *archetypes*, not 6 traders. This is archetype-level herding until
the M2 numeric engine supplies a real population. Decision record:
[docs/plans/003-context-enrichment.md](../../../docs/plans/003-context-enrichment.md).

## Newspaper Slices (plan 014)
`SimulationContext.newspaper_digest` carries the day's distilled multi-source paper
(`{theme: text | None}`, or `None` when no paper exists — missing data, never a quiet news day).
`FinancialPersonalityAgent` **replaces** that field in its serialized payload with a per-archetype
`newspaper_sections` slice — only the themes listed for its type in
`ai/config/simulation_config.py::PERSONALITY_NEWSPAPER_SECTIONS`, with null themes dropped. The full
digest is deliberately removed from personality payloads: differential information exposure (the
FOMO trader lives in the social feed, the whale reads the macro column) is the behavioral point, and
it only works if a cohort cannot see the pages it canonically ignores. Scenario, market-maker and
game-theory agents serialize the full context and read the whole digest. The paper itself is created
outside the chain by `ai/chains/daily_newspaper_chain.py` (cache-first, forward-only, never raises)
and passed in through `FinancialSimulationChain.run(snapshot, newspaper_digest=...)`.
Decision record: [docs/plans/014-daily-newspaper.md](../../../docs/plans/014-daily-newspaper.md).

## Final-Bias Synthesis
`SimulationReportAgent` derives the final bias from a **weighted vote across population pressure, game-theory bias, and market-maker bias** (short-term, medium-term, and confidence each use their own weights). The weights are a tunable policy that lives in the agent code — treat that as the source of truth rather than copying the current percentages here.

**A tie never yields a direction.** `_weighted_bias_vote` used to end in `max(scores, key=...)`, which returns the *first* key holding the maximum — and `"bullish"` was first in the dict literal, so bullish won every tie, including the all-zero tie reached when no label parsed. Ties now resolve to `neutral`, and a label outside `VALID_BIASES` is collected and disclosed in `result.warnings` instead of being silently dropped. Do not restore a tie-break that depends on declaration order.

## Verdict Degeneracy (2026-08-29)
The 12 runs of 2026-08-15..28 returned `final_short_term_bias = "bullish"` **12 times out of 12**, through a +26% rally, at a 64% hit rate that was exactly the window's up-day base rate. A constant scores the base rate of whatever it names, so accuracy alone could never have surfaced it. Four defects lined up, and each has a guard:

1. **The population could not buy.** Four of six archetypes returned zero `BUY` decisions; 83% of simulated capital sat in cohorts whose BUY branch was unreachable in a trending regime. `methodical_investor` (30% of capital) gated BUY on an absolute `rsi < 35` that an uptrend never visits, and `cautious_investor` gated SELL on an OR of three conditions — one being "high volatility", ~always true in crypto — while gating BUY on an AND of three. Both now have reachable, two-sided rules. **`whale_accumulator` was left alone deliberately**: selling into a rally is the distribution this product exists to detect, not a bug.
2. **Every BUY branch must stay reachable in the regime it will actually see.** An absolute technical threshold is a dead branch for the whole of a trend. Prefer thresholds relative to the current structure. Pinned by `tests/unit_tests/simulation/agents/test_archetype_reachability.py`.
3. **The game theorist was anchored on the market maker.** See *Market-Maker Evidence* below.
4. **Nothing measured constancy.** `TrackRecordReport` now carries `bias_variance` and `archetype_variance`; the `evaluate` CLI prints the verdict spread beside every hit rate and shouts when either is degenerate. A hit rate without its spread is unreadable — do not print one alone.

## Market-Maker Evidence (fix B2b)
Steps 3 and 4 stay sequential (see *Execution Order*), but the game theorist now receives the market maker's **evidence** — crowded side, strategy, hunt zone, risk to that strategy, utility score — and **not its verdict**. It used to be handed `Short-term bias: bullish` and then asked for a short-term bias of its own; across all 12 stored runs the two agreed 12/12. That is anchoring, not confirmation, and `SimulationReportAgent` went on to weight the pair as two independent voters (0.60 combined) against the population's 0.40, so one opinion outvoted the population every run. `build_market_maker_evidence_summary` owns the boundary and `WITHHELD_FROM_GAME_THEORIST` names the withheld fields. **Do not add a directional field to that summary.**

## Rules
1. **All agents catch all exceptions and return a fallback.** No simulation agent may raise; errors append to `warnings`.
2. **`PopulationSimulationAgent` and `SimulationReportAgent` make zero LLM calls** — pure aggregation. Adding an LLM call is a design violation.
3. **All prompts come from `ai/prompts/`.** Never inline prompt strings in agents.
4. **`disclaimer` fields are always non-empty**, including fallback paths.
5. **Agents accept `SimulationContext`** as input — never raw dicts or positional price values.
6. **`SimulationReportAgent` echoes `latest_price` from the context** into the result, so a persisted run is scoreable on its own. Do not drop it when editing the result construction. (`ml_prediction` / `ml_confidence` were echoed here until the XGBoost pipeline was removed on 2026-08-15; the fields no longer exist on `SimulationContext` or `SimulationResult`, and their absence is asserted in `tests/integration_tests/simulation/test_financial_simulation_chain.py`.)

## The ledgered crowd (plan 015, 2026-09-17)
`PersonaAgent` is the per-person counterpart of `FinancialPersonalityAgent` and lives beside it, not instead of it. Differences that are load-bearing:
- **One agent per persona, one service instance per agent.** Token usage is read off the service after the call; a shared client would race across 36 concurrent calls. Agents are closed (`aclose`) at the end of the day.
- **The model is a persona column, not a config constant.** `AI_SETTINGS.persona_config(model_key)` mints the config for `openai:gpt-5-mini`, `openai:gpt-5-nano`, `groq:openai/gpt-oss-120b`, `groq:openai/gpt-oss-20b`. gpt-5 runs at `reasoning_effort="low"` — measured 2026-09-17, `minimal` returns valid JSON and the wrong trigger 5 times in 8. gpt-oss-20b is parsed from text (Groq's JSON validator, not the model, rejected valid answers).
- **The agent returns a decision and never raises**; a failed call is a HOLD with `is_fallback=True` and `fallback_reason`, stored as such. The ledger (`core/crowd/ledger.py`) turns the decision into an order under the archetype cap; the agent never touches money.
- **Input contract is fixed and hashed.** Seven blocks in order (`me, market, sentiment, my_pages, social, wallet, my_journal`, see `ai/prompts/simulation/persona_prompts.py`); `input_hash` is stored per call so a day can be replayed and diffed.
- **Triggers are ordered and named.** The prompt lists triggers in priority order; the persona must name the trigger it acted on or return `"none"`. The conflict case (underwater on a down day while trader sentiment is still positive) is what forced the ordering — keep a conflict example in every archetype's examples.
