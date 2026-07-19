# ai/schemas/simulation — Simulation Pydantic Schemas

## Purpose
The Pydantic data contracts that flow between simulation agents (context → scenarios → personality decisions → market pressure → market-maker/game-theory → final result). Pure data models — no LLM calls, no I/O.

## Key Invariants
- `PersonalityDecision.market_impact = capital_share × confidence` (computed in the agent, not the LLM). `population_share` is not a factor — `capital_share` already sums to 1.0 across archetypes, so including it would double-count cohort size.
- `MarketPressureResult` buy + sell + hold shares sum to ≈ 1.0.
- `GameTheoryEvaluation.disclaimer` and `MarketMakerDecision.disclaimer` are always non-empty.
- `OracleScenarioSet.scenarios` holds 3–5 items (enforced by agent fallback).
- All probability fields are `float` in `[0.0, 1.0]`; `SimulationResult.final_confidence` carries a `ge=0.0, le=1.0` constraint.

## Rules
1. **No logic in schemas** — validators only for normalization (strip, lower). No business logic.
2. **No LLM imports** — schemas must not import from `ai/agents/` or `ai/services/`.
3. **Enums inherit `(str, Enum)`** so they serialize correctly to JSON.
4. **`disclaimer` fields are always required** — agents must populate them, including on fallback paths.
