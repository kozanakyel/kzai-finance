# Plan 006 — Numeric Population Engine (M2)

> **Status:** ✅ Complete (2026-07-24) — engine shipped **and exit criterion MET** with the realism-tuned default θ (see §8) · **Cost:** $0.00 (zero LLM calls)
> **Type:** Roadmap slice — Month 2 ([ROADMAP §5](../ROADMAP.md#5-roadmap--6-months) · [§7 GA architecture](../ROADMAP.md#7-ga-calibration-architecture-designed-now-built-m3))
> **Scope note:** engine only. The LLM parameter mapper and the Streamlit playground page are
> deliberate follow-ups (plans 007/008) — this slice must first prove the engine can reproduce
> real-market statistics at all.

---

## 1. Goal

Phase 2's simulation has six LLM personalities; [ROADMAP §5](../ROADMAP.md#5-roadmap--6-months) calls
its M2 successor "the hardest scientific step" for a reason: six archetype representatives cannot
produce fat tails, volatility clustering, or any of the stylized facts a market simulation must
reproduce to be *credible* rather than narrated. The `MarketPressureResult` schema already carries
the caveat — N=6 archetypes, "a real population arrives with the M2 numeric engine." This plan is
that engine.

`ai/engine/` (new): a pure-numpy, zero-LLM, seeded, time-stepped population simulation — six
archetype cohorts of Pareto-capitalized agents moving through a shared behavioral state machine,
their aggregate excess demand driving an asymmetric price-impact update. Its output is scored by
WS1's `stylized_facts_distance` ([plan 001](001-stylized-facts-foundation.md)) against real BTC —
the realism score the roadmap promises and the fitness the M3 GA will minimize.

**Exit criterion** (from §5, *reported, never unit-asserted*): over 10 independent replications the
engine's simulated returns show **excess kurtosis > 0** and **positive abs-return ACF at lags
1–20**, with the realism score printed next to the real-BTC reference. A new `main.py
engine-realism` command reports it; unit tests assert only mechanics.

```mermaid
flowchart LR
    THETA["EngineParams (theta)<br/>~26 bounded genes"] --> ENG["population_engine.run()<br/>numpy · seeded · ms per run"]
    PROF["DEFAULT_PERSONALITY_PROFILES<br/>(defaults for shares + traits)"] --> THETA
    ENG --> RES["EngineRunResult<br/>prices · state fractions · herding series"]
    RES --> REAL["realism()<br/>compute_stylized_facts + distance"]
    BTC[("real BTC closes")] --> REAL
    REAL --> CLI["main.py engine-realism<br/>kurtosis · abs-ACF · distance"]
    THETA -.->|"to_vector / GENE_SPECS"| GA["M3 GA chromosome"]
    RES -.->|"JSON-safe"| APP["plan 008 playground page"]
```

Out of scope here, parked deliberately: the daily LLM→parameters mapper (007), the playground page
(008), strategy-switching agents, Tedeschi network herding, on-chain wealth calibration
([ROADMAP §10](../ROADMAP.md#10-idea-backlog--extension-points)), and any numpy mirror of
`core/analytics` (D7).

---

## 2. The one decision that matters — representative agents, not fraction vectors

The tempting implementation is six state-*fraction* vectors (one per archetype) flowing through
Markov matrices — tiny, fully vectorized, deterministic. It is also the version that cannot work.
Fraction flow makes every member of an archetype identical, which collapses the Pareto capital
distribution to the scalar `capital_share[i]` — and heavy-tailed capital is the fat-tail generator.
A single whale-sized agent flipping from HOLDING to PANIC_SELLING *is* the demand shock that
produces a crash-sized return; averaged into a fraction, it becomes a smooth drift and the output
returns come out near-Gaussian. The realism criterion would fail by construction, and we would waste
M3 tuning parameters against a representation that cannot express the target.

So: **agent-level arrays**. `n_agents = 384` representative agents (structural, not a gene), split
across archetypes by `population_shares`, each with capital drawn once per run from a Pareto(α)
within its archetype and rescaled so archetype totals equal `capital_shares` exactly (the GA's
share genes stay exact; α controls only within-archetype concentration). Per-agent multinomial
state transitions supply the finite-size idiosyncratic noise fraction flow lacks. 384 agents × 400
steps is still well inside the ms-per-run budget §7 requires, and if agent noise ever proves
excessive the fraction design is recoverable by setting cohort sizes to 1 — the reverse migration
would be a rewrite.

---

## 3. Other design decisions

| # | Decision | Rationale |
| :-- | :-- | :-- |
| D1 | **Package, not single file**: `ai/engine/{__init__,parameters,population_engine}.py` + `ai/engine/AGENTS.md` + `tests/unit_tests/engine/`. | `parameters.py` holds θ so the M3 GA imports the chromosome without importing the dynamics (no circulars: future `calibration.py` imports both). numpy is fine under `ai/` (precedent: `ai/ml/feature_engineering.py`); `core/` stays pydantic + stdlib. |
| D2 | **Hard gene/structure split.** `EngineParams` = the ~26 bounded, GA-calibratable genes (§4 table). `EngineStructure` = fixed non-genes: `n_agents=384`, `steps=400`, `initial_price`, buy/sell state intensities, `max_step_impact`. `GENE_SPECS` registry + `to_vector`/`from_vector` round-trip, pinned by test. | The chromosome must not silently grow or reorder — that contract *is* the M3 interface. Shares get a renormalizing validator (GA mutates freely, model self-repairs to the simplex). |
| D3 | **One shared 6-state space** — WATCHING, ACCUMULATING, FOMO_BUYING, HOLDING, EXITING, PANIC_SELLING — with six per-archetype matrices *generated*, never hand-written: one base template (~14 named nonzero constants) × multipliers from the existing profile traits (`risk_tolerance`, news/technical/sentiment sensitivity) × the trend/herding signals, rows renormalized. | 6 archetypes × 6×6 free entries = 216 numbers is uncalibratable. The template-times-traits form keeps all behavioral variation attributable to ~26 genes + 4 already-shipped traits, and archetypes differ in *propensities*, not topology (roadmap: "seller states incl. panic_sell" — one state space). |
| D4 | **Memory + regime gating**: per-archetype EWMA of simulated log returns, λᵢ = 2/(mᵢ+1) with `memory_windows` genes; the clipped trend signal gᵢ scales buy-side cells when positive, sell-side when negative. **Imitation channel**: when \|herding_direction\| (reused from `core.analytics`) exceeds `herding_threshold`, agents in neutral states jump toward the majority side with probability `imitation_strength × sentiment_sensitivityᵢ × (\|h\|−τ)/(1−τ)`, folded into the matrix *then* renormalized. | The roadmap's regime gate and its named key realism lever, kept as one stochastic matrix per archetype per step — no un-normalized side channel. FOMO's 3-bar memory vs the methodical investor's 30-bar memory is what makes cohorts chase or fade the same move. |
| D5 | **Price update**: `e_t=(D−S)/W_total ∈ [−1,1]`; `impact = a_up·e` if `e ≥ 0` else `a_down·e` (default `a_down > a_up`), clamped by `max_step_impact`; noise is **proportional** `p_t·σ·z_t` (the roadmap's `+δ` made scale-invariant — additive absolute noise would change behavior with `initial_price`); price floor + finiteness guards, clamp not raise. D and S are `active_fraction ×` capital-weighted state intensities (ACCUMULATING 0.5 / FOMO_BUYING 1.0; EXITING 0.5 / PANIC_SELLING 1.0). | Asymmetric impact is what lets crashes run steeper than rallies — the left fat tail `hill_left` measures. Dynamic market fraction (`base_active_fraction` + trend coupling) is the roadmap's remaining M2 term. |
| D6 | **API + boundary**: `run(params, *, steps, seed, structure) → EngineRunResult`; `replicate(params, *, steps, seeds) → list[EngineRunResult]` (the §7 "10 independent replications" batch call); `realism(results, real_prices) → RealismReport` calling `compute_stylized_facts` + `stylized_facts_distance` directly. All public DTOs are pydantic with **python floats only** (`.tolist()` at the boundary) — numpy never escapes `ai/engine/`, and `EngineRunResult` is JSON-safe for the plan-008 playground. Every public function takes an explicit `seed`. | ai → core is the allowed import direction; core stays stdlib-pure with no numpy crossing in. Determinism is a GA requirement, not a nicety. |
| D7 | **No numpy mirror of `core/analytics` yet.** | The engine calls `compute_stylized_facts` once per run (sub-ms on 400 returns). The mirror is the documented M3 escape hatch in the `stylized_facts.py` docstring — add it only if GA fitness profiling demands it, pinned by an equality test. |

---

## 4. The θ chromosome (D2 detail)

All fields `Field(ge=…, le=…)`; defaults seeded from `DEFAULT_PERSONALITY_PROFILES`
(`ai/config/simulation_config.py`) where a source exists. Archetype-indexed genes follow the frozen
`ARCHETYPE_ORDER` (FOMO_TRADER, METHODICAL_INVESTOR, WHALE_ACCUMULATOR, CAUTIOUS_INVESTOR,
SPECULATOR, PANIC_SELLER).

Defaults below are the **realism-tuned θ** that meets the exit criterion (§8; tuned 2026-07-24 —
the original hand-set values are recorded in the §8 iteration history). Several genes sit on
their bounds (`herding_threshold`, `trend_beta`, `eps_*`, `activity_trend_coupling`) — hand-tuning
pushed them there; the M3 GA searches the same pinned bounds.

| Genes | Field | Bounds | Default | Source |
| :-- | :-- | :-- | :-- | :-- |
| 1–6 | `population_shares` ×6 | [0.005, 0.6] | (.25, .20, .03, .30, .15, .07) | existing profiles |
| 7–12 | `capital_shares` ×6 | [0.005, 0.6] | (.10, .30, .35, .15, .07, .03) | existing profiles |
| 13–18 | `memory_windows` ×6 (int) | [2, 60] | (30, 60, 60, 60, 45, 20) | roadmap "per-personality memory windows"; long memories = persistent vol regimes (§8), rank order preserved |
| 19 | `a_up` | [0.001, 0.5] | 0.35 | price impact, up |
| 20 | `a_down` | [0.001, 0.8] | 0.65 | asymmetric impact (D5) |
| 21 | `noise_sigma` | [0.0, 0.05] | 0.012 | δ noise scale; dilutes the short-lag ACF overshoot, lifts σ toward real |
| 22 | `herding_threshold` | [0.05, 0.9] | 0.05 | imitation trigger (D4) |
| 23 | `imitation_strength` | [0.0, 1.0] | 0.90 | **the key realism lever** |
| 24 | `trend_beta` | [0.5, 30.0] | 30.0 | reaction coefficient EWMA→transitions |
| 25 | `pareto_alpha` | [1.1, 3.0] | 1.2 | Kamyab research constant; a gene so on-chain calibration (§10 backlog) can move it |
| 26 | `base_active_fraction` | [0.1, 1.0] | 0.45 | dynamic market fraction floor |
| 27–28 | `eps_entry`, `eps_exit` | [−0.3, 0.3] | −0.3 | global Markov perturbations; negative = slow recirculation → long regimes (§8) |
| 29 | `activity_trend_coupling` | [0.0, 2.0] | 2.0 | market fraction grows with \|trend\| |

---

## 5. Files

**Engine (`ai/engine/` — new package)**
- `parameters.py` — `AgentState`, `ARCHETYPE_ORDER`, `EngineParams`, `EngineStructure`,
  renormalizing validators, `GeneSpec`, `GENE_SPECS`, `to_vector()`, `from_vector()`
- `population_engine.py` — base transition template constants,
  `build_transition_matrices()`, `sample_population()`, `run()`, `replicate()`, `realism()`,
  `EngineRunResult`, `RealismReport`
- `__init__.py` — re-exports; `AGENTS.md` — invariants (zero LLM/network/I-O, explicit seeds,
  numpy stays inside, DTOs carry python floats)

**CLI**
- `main.py` — `engine-realism` subcommand (`--symbol --steps --replications --seed [--json-out]`),
  handler reuses the existing close-price loading used by `metrics`; whitelist + dispatch entries

**Docs** — `ai/engine/AGENTS.md` (new), root `AGENTS.md`, `README.md`, `ROADMAP.md` §1/§5/§6,
`docs/README.md`, `.claude/CLAUDE.md`

No migration, no schema change, no new dependency (`numpy>=1.26.0` is already direct in
`requirements.txt`). Nothing in `ai/agents/simulation/` changes — the LLM chain and the numeric
engine are siblings until plan 007 wires a mapper between them.

---

## 6. Implementation order

Each step lands with its tests green before the next starts.

1. `parameters.py` — θ, structure, `GENE_SPECS`, vector round-trip → `test_parameters.py`
2. Transition builder — template × traits × signals → `test_transitions.py`
3. Pareto capital sampling → `test_capital.py`
4. Step loop + `run()` — EWMA trends, imitation, D/S, price update, guards → `test_engine_run.py`
5. `replicate()` → `test_replications.py`
6. `realism()` bridge to `core.analytics` → `test_realism_bridge.py`
7. `main.py engine-realism` → `test_engine_realism_command.py`
8. Docs sweep (files above) + flip this plan to ✅ with live verification output

---

## 7. Tests (all zero-LLM, zero-network, seeded)

`tests/unit_tests/engine/` (new):

| File | Asserts |
| :-- | :-- |
| `test_parameters.py` | bounds enforced; share renormalization; defaults equal `DEFAULT_PERSONALITY_PROFILES` shares; `to_vector`/`from_vector` round-trip; `from_vector` clips out-of-bounds; `len(GENE_SPECS)` pinned — the chromosome cannot silently grow |
| `test_transitions.py` | every generated matrix row-stochastic (rows sum to 1 ± 1e-12, entries ≥ 0) under randomized trend/herding inputs; positive trend raises WATCHING→ACCUMULATING vs baseline; herding above threshold shifts neutral-state mass toward the majority, below threshold no imitation channel |
| `test_capital.py` | per-archetype capital sums exactly to `capital_shares`; Hill index of a large seeded sample ≈ α (loose tolerance); same seed → identical capital vector |
| `test_engine_run.py` | same seed → identical `prices` list; different seeds differ; all prices positive and finite; `state_fractions` rows sum to 1 every step; length consistency; perf smoke (400 steps < 0.5 s — generous CI bound for the ms target) |
| `test_replications.py` | `replicate` length == `len(seeds)`; element *k* identical to `run(seed=seeds[k])` |
| `test_realism_bridge.py` | `RealismReport.model_dump_json()` round-trips (proves the python-float boundary); with forced symmetric alternating excess demand, `a_down > a_up` → negative mean return; default params, 400 steps → `excess_kurtosis` is not `None` and finite. **Mechanics only — the "kurtosis > 0, positive abs-ACF" science claim lives in the CLI report, never in a test that would go red on an honest negative result.** |
| `test_engine_realism_command.py` | CLI wiring with stubbed price source, mirroring `tests/unit_tests/analytics/test_metrics_command.py` |

---

## 8. Verification

```bash
venv/Scripts/python.exe -m pytest tests/unit_tests/engine -q
venv/Scripts/python.exe -m pytest tests/unit_tests -q
venv/Scripts/python.exe main.py engine-realism --symbol BTCUSDT --replications 10 --seed 42
```

The last command prints, per replication and as means: excess kurtosis, abs-return ACF at lags
1/5/10/20, Hill left/right, and `stylized_facts_distance` with its per-metric contributions —
next to the real-BTC reference targets from [plan 001](001-stylized-facts-foundation.md)
(excess kurtosis ≈ 7.0, `acf_abs_1` ≈ 0.20 on the 400-bar window). **Acceptance for this plan is
that the report runs and is honest — not that the first parameter set passes.** The exit criterion
(kurtosis > 0, positive abs-ACF at lags 1–20) is expected to take hand-iteration on
`imitation_strength` / `herding_threshold`; the roadmap's risk buffer already budgets M3 time if it
resists ([ROADMAP §5](../ROADMAP.md#5-roadmap--6-months), risk buffer).

**Live result (2026-07-24, 465 Binance closes, 10 replications × 400 steps, seeds 42–51):**

```
Tests: tests/unit_tests/engine 74 passed · full suite 332 passed, 78 skipped
Engine speed: ~102 ms/run
Default θ:   kurtosis −0.072 · acf_abs_1 −0.037 · σ 0.0051   →  NOT MET (honest)
Real BTC:    kurtosis  6.818 · acf_abs_1  0.174 · σ 0.0216
Mean realism distance: 1.53 — top gaps: acf_abs_10, hill_right, acf_abs_1
```

First lever probe (same seeds, 10 replications each) confirms the §8 risk analysis:

| Variant | kurtosis | acf_abs_1 |
| :-- | --: | --: |
| default | −0.072 | −0.037 |
| imitation 0.9, threshold 0.10 (herding alone) | −0.066 | −0.037 |
| + a_up 0.12 / a_down 0.22 / trend_beta 20 | **+0.199** | **+0.088** |
| + noise_sigma 0.012 on top | −0.014 | −0.010 |

Herding alone does nothing at default impact — the price barely moves, trends stay ≈ 0, the
imitation channel never fires. Impact + herding together flip kurtosis and clustering positive;
raw Gaussian noise *dilutes* tails. The iteration path is the behavioral levers, exactly as §8
predicted.

**Realism iteration (2026-07-24, ~120 seeded 10-replication evaluations) — criterion MET.**
The blocker after the first probe was `acf_abs_20`: every impact/herding combination left it
negative (≈ −0.02) while lags 1–10 went positive. Diagnosis: the state machine recirculates
through a ~40-step boom→exhaustion→crash→re-entry limit cycle, and lag 20 sits at its
anti-correlated half-period. Two families were tested against it: *sparse bursts* (raise
`herding_threshold` so imitation fires rarely/irregularly — failed; capital-weighted \|h\| rarely
exceeds 0.3, the channel just switches off) and *slow regimes* (stretch the cycle far past 40
steps) — which worked. The slow-regime ingredients, each confirmed by one-lever sweeps:
`eps_entry = eps_exit = −0.3` (slower baseline recirculation), long `memory_windows` (the
population-weighted trend — and with it the activity/volatility level — decays over tens of bars),
`activity_trend_coupling = 2.0` with `base_active_fraction = 0.45` (wide activity range without
saturating the cap), `pareto_alpha = 1.2` (heavier whales → bigger demand shocks), impact scaled
to `a_up = 0.35 / a_down = 0.65`, and finally `noise_sigma = 0.012` — *after* the behavioral
signal exists, proportional noise stops being anti-kurtotic and instead dilutes the lag-1 ACF
overshoot while lifting σ toward the real 0.0216. The tuned θ (§4 defaults) meets the criterion
on **four independent seed bases** (42/777/1000/2026), not just the official one — margins
min `acf_abs_20` ≈ +0.011, min kurtosis ≈ +0.57.

**Official verification (2026-07-24, 465 Binance closes, 10 replications × 400 steps, seeds 42–51):**

```
Tests: tests/unit_tests/engine 74 passed · full suite 332 passed, 78 skipped
Engine speed: ~88 ms/run
Tuned θ:     kurtosis +0.860 · acf_abs 1/5/10/20 = +0.343/+0.073/+0.033/+0.011 · σ 0.0192
Real BTC:    kurtosis  6.817 · acf_abs 1/5/10/20 = +0.174/+0.129/−0.025/+0.002 · σ 0.0216
Mean realism distance: 1.0053 (default θ before tuning: 1.53)
Exit criterion — excess kurtosis > 0        : MET
Exit criterion — abs-ACF > 0 at lags 1/5/10/20: MET
```

Known honest gaps for the M3 GA: kurtosis magnitude (0.86 vs 6.8 — tails are fat but not *that*
fat), `acf_return_1` overshoot (+0.41 vs ≈ 0 — the trend feedback leaves too much raw-return
momentum), and `acf_abs_1` overshoot (0.34 vs 0.17). Several genes sit on their §4 bounds, so the
GA inherits a boundary-heavy but *feasible* starting point — exactly what `GENE_SPECS` is for.

**Cost note.** $0.00 — the engine and its tests never touch an LLM or the network; `engine-realism`
reads closes through the same free path as `metrics`.

**Risks.** (1) *Realism doesn't reproduce* → the two isolated levers are the imitation channel and
agent-level multinomial noise; `DistanceResult.contributions` names which fact is failing; M3 is the
budgeted iteration window. (2) *Parameter explosion* → gene/structure split, one base template,
`GENE_SPECS` pinned by test. (3) *Representation wrong* → §2 records the reasoning; `n_agents` is
structural, so scaling it is a one-line experiment, and cohort-size-1 recovers the fraction design.

---

## 9. What this unblocks

- **M3 GA** — the chromosome (`GENE_SPECS` + `to_vector`/`from_vector`) and the fitness
  (`stylized_facts_distance`, unchanged since [plan 001](001-stylized-facts-foundation.md)) are both
  fixed contracts after this plan; `replicate()` is the 10-replication evaluation call in
  [ROADMAP §7](../ROADMAP.md#7-ga-calibration-architecture-designed-now-built-m3).
- **Plan 007** — the LLM parameter mapper has a typed target: it emits an `EngineParams` delta, one
  cheap call per day, never per-step decisions.
- **Plan 008 / App v0.2** — `EngineRunResult` is JSON-safe by design; the playground page renders
  its price paths, state-fraction evolution and realism score with zero additional plumbing.
- **M4** — numeric trading-bot archetypes join as additional cohorts in the same state machine;
  §10 backlog rows gated on "Engine (M2)" (EWMA expectation, behavioral bias profile schema,
  on-chain wealth calibration) all become parameter work, not architecture work.

---

*For informational purposes only. Not financial advice.*
