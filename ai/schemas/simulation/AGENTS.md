# ai/schemas/simulation — Simulation Pydantic Schemas

## Purpose

All Pydantic schemas that flow through the simulation pipeline. These are pure data models — no LLM calls, no I/O. They define the contract between simulation agents.

## Schema Dependency Order

```
SimulationContext       ← shared input; built from MarketSnapshot
  ↓
OracleScenarioSet       ← attached to context after ScenarioGeneratorAgent
  ↓
PersonalityDecision     ← output of each FinancialPersonalityAgent
  ↓
MarketPressureResult    ← aggregated from PersonalityDecision[]
  ↓
MarketMakerDecision     ← output of MarketMakerAgent
GameTheoryEvaluation    ← output of GameTheoristAgent
  ↓
SimulationResult        ← final output; assembles all above
```

## Files

| File | Key Models |
| :--- | :--- |
| `simulation_context.py` | `SimulationContext` — immutable input bundle for all agents |
| `personality.py` | `FinancialPersonalityType`, `MarketAction`, `FinancialPersonalityProfile`, `PersonalityDecision` |
| `population.py` | `MarketPressureResult` |
| `scenario.py` | `ScenarioType`, `FutureScenario`, `OracleScenarioSet` |
| `game_theory.py` | `TrapType`, `GameTheoryEvaluation` |
| `market_maker.py` | `MarketMakerDecision` |
| `simulation_result.py` | `SimulationResult` (final output) |

## Key Invariants

- `PersonalityDecision.market_impact = population_share × capital_share × confidence`
- `MarketPressureResult.total_buy + total_sell + total_hold ≈ 1.0`
- `GameTheoryEvaluation.disclaimer` and `MarketMakerDecision.disclaimer` must always be non-empty
- `OracleScenarioSet.scenarios` must have 3-5 items (enforced by agent fallback)
- All probability fields are `float` in range `[0.0, 1.0]`
- `final_confidence` in `SimulationResult` has `ge=0.0, le=1.0` Pydantic constraint

## Rules

1. **No logic in schemas.** Validators only for normalization (strip, lower). No business logic.
2. **No LLM imports.** Schemas live in `ai/schemas/` and must not import from `ai/agents/` or `ai/services/`.
3. **Enums use `str` base.** All enums inherit `(str, Enum)` so they serialize correctly to JSON.
4. **`disclaimer` fields are always required.** Agents must always populate them.
