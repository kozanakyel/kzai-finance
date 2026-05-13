# ai/agents/simulation — Financial Market Simulation Agents

## Purpose

Multi-agent behavioral finance simulation. These agents model six types of market participants, aggregate their decisions into quantitative market pressure, then apply game theory and market maker analysis to produce a `SimulationResult`.

## Agent Execution Order

```
ScenarioGeneratorAgent   → OracleScenarioSet          (step 1)
  ↓ (scenarios attached to context)
6× FinancialPersonalityAgent (parallel)                (step 2)
  ↓
PopulationSimulationAgent  → MarketPressureResult      (step 3, no LLM)
  ↓
MarketMakerAgent     ──┐                               (step 4a, parallel)
GameTheoristAgent    ──┘                               (step 4b, parallel)
  ↓
SimulationReportAgent → SimulationResult               (step 5, no LLM)
```

All steps are orchestrated by `ai/chains/financial_simulation_chain.py`.

## Files

| File | Class | LLM? | Notes |
| :--- | :--- | :---: | :--- |
| `scenario_generator_agent.py` | `ScenarioGeneratorAgent` | Yes | Returns `OracleScenarioSet`; fallback = 3 default scenarios |
| `financial_personality_agent.py` | `FinancialPersonalityAgent` | Yes | One instance per profile; fallback = HOLD with `confidence=0.0` |
| `population_simulation_agent.py` | `PopulationSimulationAgent` | **No** | Runs 6 personality agents via `asyncio.gather()`; pure math aggregation |
| `game_theorist_agent.py` | `GameTheoristAgent` | Yes | Trap detection + payoff analysis; fallback = neutral with disclaimer |
| `market_maker_agent.py` | `MarketMakerAgent` | Yes | Liquidity incentive model; fallback = neutral with disclaimer |
| `simulation_report_agent.py` | `SimulationReportAgent` | **No** | Weighted bias vote (pop 40%, game 35%, mm 25%); assembles `SimulationResult` |

## Market Impact Formula

```
market_impact = population_share × capital_share × confidence
```

Applied in `FinancialPersonalityAgent` after LLM response is parsed. The `PopulationSimulationAgent`
uses these values to compute buy/sell/hold pressure ratios.

## Default Personality Profiles

Defined in `ai/config/simulation_config.py` as `DEFAULT_PERSONALITY_PROFILES`.

| Type | Population | Capital |
| :--- | :---: | :---: |
| FOMO Trader | 25% | 10% |
| Methodical Investor | 20% | 30% |
| Whale Accumulator | 3% | 35% |
| Cautious Investor | 30% | 15% |
| Speculator | 15% | 7% |
| Panic Seller | 7% | 3% |

## Weighted Bias Vote (SimulationReportAgent)

| Signal | Weight |
| :--- | :---: |
| Population pressure | 40% |
| Game theory bias | 35% |
| Market maker bias | 25% |

## Rules

1. **All agents catch all exceptions and return a fallback.** No simulation agent may raise. Errors are appended to `warnings`.
2. **`PopulationSimulationAgent` must have zero LLM calls.** It only calls other agents via `asyncio.gather()` and performs math.
3. **`SimulationReportAgent` must have zero LLM calls.** It only reads the results from previous agents.
4. **All prompts come from `ai/prompts/simulation/`.** Never inline prompt strings in agents.
5. **`disclaimer` fields must always be non-empty.** Agents must populate them even in fallback paths.
6. **Agents accept `SimulationContext` as input.** Never accept raw dicts or positional price values.
