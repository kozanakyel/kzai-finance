# ai/engine — Numeric Population Engine

Pure-numpy market simulator (plan 006, M2). Six archetype cohorts of
representative agents with Pareto-distributed capital move through a shared
6-state behavioral machine; capital-weighted excess demand drives an
asymmetric price-impact update. Scored against real prices by
`core.analytics.stylized_facts_distance` (the realism score / M3 GA fitness).

## Invariants (non-negotiable)

1. **Zero LLM, zero network, zero I/O.** Nothing in this package may call a
   service, read a file, or touch the DB. The daily LLM chain
   (`ai/agents/simulation/`) is a sibling, not a caller. The plan 007 mapper
   feeds θ in from outside: `parameter_mapping.py` here is the pure
   deterministic signals→θ tilt (imports only a schema), and the LLM half
   lives entirely in `ai/{agents,services,prompts}/simulation/`. The M3 GA
   (`calibration/`, plan 009) inherits this whole list; its one sanctioned
   seam is the `on_generation` **callback** on `calibrate()` — the
   `engine-calibrate` CLI handler passes a closure that appends the jsonl
   generation log, so all file writing stays at the caller.
2. **Every public function takes an explicit `seed`.** Determinism is a GA
   requirement: same `(params, structure, seed)` → identical output, always.
3. **numpy never escapes.** Public DTOs (`EngineRunResult`, `RealismReport`)
   carry python floats only (`.tolist()` / `float()` at the boundary) so
   results are JSON-safe for the Streamlit playground (plan 008).
4. **The chromosome is pinned.** `GENE_SPECS` + `to_vector`/`from_vector` in
   `parameters.py` are the M3 GA contract; `test_parameters.py` pins length,
   order, and bounds. Adding/removing/reordering a gene must break that test.
5. **Genes vs structure.** GA-calibratable values live on `EngineParams`
   (bounded genes); fixed configuration lives on `EngineStructure`. Never move
   a field between them casually — it changes the GA search space.
6. **Matrices are generated, never hand-written.** All six per-archetype
   transition matrices derive from the one `BASE_*` template × profile traits
   (`ai/config/simulation_config.py`) × trend/herding signals. Do not add
   per-archetype constant tables.
7. **The exit criterion is reported, not asserted.** Tests assert mechanics
   (row-stochasticity, determinism, conservation, boundedness). Whether the
   engine reproduces fat tails is judged by `main.py engine-realism` — an
   honest NOT MET must never be silenced by editing a test.
8. **No numpy mirror of `core/analytics` yet** (plan 006 D7). The engine calls
   `compute_stylized_facts` as-is; if the M3 GA becomes fitness-bound, add the
   mirror here, pinned to core's output by an equality test.

## Files

| File | Contents |
| :-- | :-- |
| `parameters.py` | `AgentState`, `STATE_ORDER`, `ARCHETYPE_ORDER`, `EngineParams` (θ, ~29 genes), `EngineStructure`, `GENE_SPECS`, `to_vector`/`from_vector` |
| `population_engine.py` | base template constants, `build_transition_matrices`, `sample_population`, `price_impact`, `run`, `replicate`, `realism`, DTOs |
| `parameter_mapping.py` | plan 007: `signals_to_params()` — deterministic, clipped tilt of θ from `EngineParameterSignals`; identity at neutral (for any `base` θ); never touches shares or memory windows |
| `forecast.py` | plan 010: `derive_forecast()` — pure replication-distribution math (`EngineForecast` DTO). Agreement fractions over N seeded runs, ties → NEUTRAL. **No `ai.ml` import** — the UP/DOWN `threshold_pct` is passed in by the chain layer (`FeatureEngineer.DIRECTION_THRESHOLD` stays the single source of truth). Persistence lives outside, in `ai/chains/engine_forecast_chain.py` |
| `calibration/genetic_calibrator.py` | plan 009 (M3): `GAConfig`, `calibrate()` (tournament k=2 · uniform crossover 0.7 · gaussian mutation 0.05 · elitism 2 · warm start from the tuned default · common-random-number fitness cache), `evaluate_theta()`, `split_windows()`, `walk_forward_check()`, `gene_deltas()`. Deliberately **not** re-exported from `ai.engine` — import `ai.engine.calibration` |

Tests: `tests/unit_tests/engine/` (all seeded, zero-LLM, zero-network).
CLI: `venv/Scripts/python.exe main.py engine-realism --symbol BTCUSDT --replications 10 --seed 42` (`--params-file <theta.json>` loads a calibrated θ)
Mapped run: `venv/Scripts/python.exe main.py engine-map --symbol BTCUSDT` (one LLM call; `--signals {...}` = $0)
Calibration: `venv/Scripts/python.exe main.py engine-calibrate --symbol BTCUSDT` ($0; writes `outputs/calibration/<run>/{generations.jsonl,theta.json,result.json}` and persists the verdict to `calibration_runs`; the M3 exit criterion — calibrated θ beats the default *out-of-sample* — is judged here, never in a test)
Daily forecast: `venv/Scripts/python.exe main.py engine-forecast --symbol BTCUSDT` (plan 010: latest MET θ + one mapper call → 64-replication verdict persisted to `simulation_runs` under `engine-numeric-v1`; `--no-llm` = $0)

## Tuning note (realism iteration, 2026-07-24 — exit criterion MET)

The shipped `EngineParams` defaults are the realism-tuned θ: the plan 006 exit
criterion (kurtosis > 0, abs-ACF > 0 at lags 1/5/10/20) is MET on four
independent seed bases. What the iteration established (full history in plan
006 §8):

- The original hand-set θ produces near-Gaussian output: with `a_up=0.04` the
  price barely moves, trends stay ≈ 0, and the imitation channel never fires.
  The feedback loop needs impact strong enough to excite the trend signal
  before herding can amplify it.
- Impact + herding alone leave `acf_abs_20` negative: the state machine runs a
  ~40-step boom→crash→re-entry limit cycle and lag 20 is its anti-correlated
  half-period. The fix is *slow regimes* — negative `eps_entry`/`eps_exit`,
  long `memory_windows`, and a wide un-saturated activity range
  (`base_active_fraction=0.45`, `activity_trend_coupling=2.0`) stretch
  volatility regimes past the 20-bar horizon.
- `noise_sigma` is anti-kurtotic when it dominates, but once the behavioral
  signal exists a moderate 0.012 *helps*: it dilutes the lag-1 ACF overshoot
  and lifts σ toward the real ≈ 0.0216.
- Capital-weighted |herding_direction| rarely exceeds 0.3 — thresholds above
  that switch the imitation channel off entirely.

Known gaps left for the M3 GA: kurtosis magnitude (≈ 0.9 vs real ≈ 6.8) and
raw-return momentum (`acf_return_1` ≈ +0.4 vs real ≈ 0).
