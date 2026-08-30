# ai/schemas/simulation — Simulation Pydantic Schemas

## Purpose
The Pydantic data contracts that flow between simulation agents (context → scenarios → personality decisions → market pressure → market-maker/game-theory → final result). Pure data models — no LLM calls, no I/O.

## Key Invariants
- `PersonalityDecision.market_impact = capital_share × confidence` (computed in the agent, not the LLM). `population_share` is not a factor — `capital_share` already sums to 1.0 across archetypes, so including it would double-count cohort size.
- `MarketPressureResult` buy + sell + hold shares sum to ≈ 1.0.
- **Herding is two independent measures, not one.** `herding_intensity` / `herding_direction` are computed over archetype **counts** (`|D−S|/N`, `(D−S)/N`, N = 6); `capital_weighted_herding` applies the same split weighted by `market_impact`. They are meant to diverge — headcount positive while capital is negative means the crowd and the capital sit on opposite sides. Do not "simplify" one into the other: a capital-only definition makes `herding_direction` identical to `buy_pressure − sell_pressure`. HOLD counts toward N but toward neither side.
- **`ContextMarketStats.realized_vol_pct` is window σ; `SimulationContext.volatility` is the latest bar's intraday range.** Two different numbers with similar names — never substitute one for the other, and say which one you mean in any prompt that uses them.
- **`SimulationResult` echoes `latest_price` from the context** so a persisted run is scoreable on its own. Keep it populated whenever the result is constructed. (`ml_prediction` / `ml_confidence` were echoed here until the XGBoost pipeline was removed on 2026-08-15; the fields no longer exist on `SimulationContext` or `SimulationResult`, and their absence is asserted in `tests/integration_tests/simulation/test_financial_simulation_chain.py`.)
- **`EngineParameterSignals` (plan 007) is frozen and reject-don't-clip.** The four signal fields
  carry hard pydantic bounds; an out-of-range LLM value fails validation (→ agent fallback to the
  default θ), it is never silently clipped. Missing fields default to neutral `0.0`. All-neutral
  signals must map to exactly `EngineParams()` through `signals_to_params()` — that identity is the
  fallback guarantee. `MappedEngineParams` is JSON-safe (floats/str/bool) for the plan 008 page.
- `GameTheoryEvaluation.disclaimer` and `MarketMakerDecision.disclaimer` are always non-empty.
- `OracleScenarioSet.scenarios` holds 3–5 items (enforced by agent fallback).
- All probability fields are `float` in `[0.0, 1.0]`; `SimulationResult.final_confidence` carries a `ge=0.0, le=1.0` constraint.

## Rules
1. **No logic in schemas** — validators only for normalization (strip, lower). No business logic.
2. **No LLM imports** — schemas must not import from `ai/agents/` or `ai/services/`.
3. **Enums inherit `(str, Enum)`** so they serialize correctly to JSON.
4. **`disclaimer` fields are always required** — agents must populate them, including on fallback paths.
5. **Statistics are nullable, never invented.** Any field derived from `core/analytics` (`rsi`, `market_stats.*`, the herding fields) defaults to `None` and stays `None` when the window is too short. The same applies to the five `SimulationContext` sentiment fields: they are `float | None` and stay `None` when the day has no sentiment row. Never substitute `0.0` — zero is a measurement, null is the absence of one.
6. **`SimulationContext.warnings` discloses a degraded context.** `build_simulation_context` records missing price/sentiment/newspaper there; the chain copies it into `SimulationResult.warnings` so the persisted run admits its own gaps. Never build a degraded context silently.
7. **`SimulationContext.newspaper_digest` is nullable at two levels (plan 014).** The whole field is `None` when no paper exists for the day, and any individual theme inside it is `None` when its source failed or yielded nothing usable. Both nulls mean *missing information* and must never be replaced by an empty string, a stale paper, or a synthetic "no significant news" entry. The theme keys are pinned by `ai/schemas/crypto/newspaper_digest.py::NEWSPAPER_THEMES`.
