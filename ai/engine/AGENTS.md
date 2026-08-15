# ai/engine — Numeric Population Engine

Pure-numpy market simulator (plan 006, M2). Six archetype cohorts of
representative agents with Pareto-distributed capital move through a shared
6-state behavioral machine; capital-weighted excess demand drives an
asymmetric price-impact update. Scored against real prices by
`core.analytics.stylized_facts_distance` (the realism score).

> **Scope note (2026-08-15).** The M3 GA calibrator, the plan 007 LLM
> parameter mapper, and the plan 010 daily numeric forecast were removed
> after the measured audit (`docs/notes/2026-08-14-reality-audit.md`): the
> forecast was a constant (NEUTRAL on all 18 scored days) and the GA's one
> real run overfit its window (NOT MET) while showing its parameters are not
> identifiable from stylized facts alone. What remains is the engine's
> original and only validated job: simulate a population and report how
> closely its output statistics match a real return series
> (`main.py engine-realism`). Historical `engine-numeric-*` rows in
> `simulation_runs` and the two `calibration_runs` rows are retained —
> append-only logs are never rewritten.

## Invariants (non-negotiable)

1. **Zero LLM, zero network, zero I/O.** Nothing in this package may call a
   service, read a file, or touch the DB. The daily LLM chain
   (`ai/agents/simulation/`) is a sibling, not a caller.
2. **Every public function takes an explicit `seed`.** Same
   `(params, structure, seed)` → identical output, always.
3. **numpy never escapes.** Public DTOs (`EngineRunResult`, `RealismReport`)
   carry python floats only (`.tolist()` / `float()` at the boundary) so
   results stay JSON-safe.
4. **The parameter vector is pinned.** `GENE_SPECS` + `to_vector`/`from_vector`
   in `parameters.py` remain the θ contract; `test_parameters.py` pins length,
   order, and bounds. Adding/removing/reordering a gene must break that test.
5. **Parameters vs structure.** Bounded behavioral values live on
   `EngineParams`; fixed configuration lives on `EngineStructure`. Never move
   a field between them casually.
6. **Matrices are generated, never hand-written.** All six per-archetype
   transition matrices derive from the one `BASE_*` template × profile traits
   (`ai/config/simulation_config.py`) × trend/herding signals. Do not add
   per-archetype constant tables.
7. **The exit criterion is reported, not asserted.** Tests assert mechanics
   (row-stochasticity, determinism, conservation, boundedness). Whether the
   engine reproduces fat tails is judged by `main.py engine-realism` — an
   honest NOT MET must never be silenced by editing a test.
8. **No numpy mirror of `core/analytics`** (plan 006 D7). The engine calls
   `compute_stylized_facts` as-is.

## Files

| File | Contents |
| :-- | :-- |
| `parameters.py` | `AgentState`, `STATE_ORDER`, `ARCHETYPE_ORDER`, `EngineParams` (θ, ~29 parameters), `EngineStructure`, `GENE_SPECS`, `to_vector`/`from_vector` |
| `population_engine.py` | base template constants, `build_transition_matrices`, `sample_population`, `price_impact`, `run`, `replicate`, `realism`, DTOs |

Tests: `tests/unit_tests/engine/` (all seeded, zero-LLM, zero-network).
CLI: `venv/Scripts/python.exe main.py engine-realism --symbol BTCUSDT --replications 10 --seed 42` (`--params-file <theta.json>` loads a stored θ)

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
