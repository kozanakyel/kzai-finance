# ai/engine — Numeric Population Engine

Pure-numpy market simulator (plan 006, M2). Six archetype cohorts of
representative agents with Pareto-distributed capital move through a shared
6-state behavioral machine; capital-weighted excess demand drives an
asymmetric price-impact update. Scored against real prices by
`core.analytics.stylized_facts_distance` (the realism score / M3 GA fitness).

## Invariants (non-negotiable)

1. **Zero LLM, zero network, zero I/O.** Nothing in this package may call a
   service, read a file, or touch the DB. The daily LLM chain
   (`ai/agents/simulation/`) is a sibling, not a caller — plan 007 wires the
   one-call parameter mapper between them.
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

Tests: `tests/unit_tests/engine/` (all seeded, zero-LLM, zero-network).
CLI: `venv/Scripts/python.exe main.py engine-realism --symbol BTCUSDT --replications 10 --seed 42`

## Tuning note (first measurements, 2026-07-24)

Default θ produces near-Gaussian output (kurtosis ≈ −0.07): with `a_up=0.04`
the price barely moves, trends stay ≈ 0, and the imitation channel never
fires. Raising impact + herding together (`imitation_strength=0.9,
herding_threshold=0.10, a_up=0.12, a_down=0.22, trend_beta=20`) flips
kurtosis and `acf_abs_1` positive — the feedback loop needs impact strong
enough to excite the trend signal before herding can amplify it. Raw
`noise_sigma` *dilutes* tails (Gaussian noise is anti-kurtotic); prefer the
behavioral levers.
