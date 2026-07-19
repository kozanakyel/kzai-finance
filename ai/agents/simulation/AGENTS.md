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

## Final-Bias Synthesis
`SimulationReportAgent` derives the final bias from a **weighted vote across population pressure, game-theory bias, and market-maker bias** (short-term, medium-term, and confidence each use their own weights). The weights are a tunable policy that lives in the agent code — treat that as the source of truth rather than copying the current percentages here.

## Rules
1. **All agents catch all exceptions and return a fallback.** No simulation agent may raise; errors append to `warnings`.
2. **`PopulationSimulationAgent` and `SimulationReportAgent` make zero LLM calls** — pure aggregation. Adding an LLM call is a design violation.
3. **All prompts come from `ai/prompts/`.** Never inline prompt strings in agents.
4. **`disclaimer` fields are always non-empty**, including fallback paths.
5. **Agents accept `SimulationContext`** as input — never raw dicts or positional price values.
