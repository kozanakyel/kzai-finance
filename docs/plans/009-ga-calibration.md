# Plan 009 — GA Calibration + Dashboard (M3)

> **Status:** 🚧 In progress · **Cost:** $0 — pure numpy + file reads; the GA never touches an LLM
> **Type:** Roadmap slice — Month 3 ([ROADMAP §5](../ROADMAP.md#5-roadmap--6-months): "GA calibrates
> engine parameters (fitness = stylized-facts distance; walk-forward validation)"; architecture
> pre-designed in [ROADMAP §7](../ROADMAP.md#7-ga-calibration-architecture-designed-now-built-m3))
> **Depends on:** [plan 006](006-population-engine.md) (engine, `GENE_SPECS` chromosome contract,
> `replicate`, tuned default θ), [plan 001](001-stylized-facts-foundation.md)
> (`stylized_facts_distance` — the fitness), [plan 008](008-engine-playground.md) (page/chart conventions)

---

## 1. Goal

A pure-numpy genetic algorithm searches the 29-gene θ space to minimize the mean stylized-facts
distance between engine-generated series and real closes on calibration window **A**, then a
walk-forward gate re-scores the winner against the tuned default on a **disjoint, more recent
holdout window B with fresh seeds**. Best-θ-per-generation streams to
`outputs/calibration/<run>/generations.jsonl`; the final verdict lands in `result.json`; a new $0
page `app/pages/6_GA_Calibration.py` renders convergence, in/out-of-sample comparison, per-metric
contributions, gene deltas, and the verdict badge.

```mermaid
flowchart LR
    CLOSES["real closes<br/>window 550"] --> SPLIT["split_windows<br/>A = older 400 · B = recent 150"]
    SPLIT --> REAL_A["StylizedFactsReport (A)<br/>computed once"]
    GA["calibrate() — pure numpy<br/>pop 50 · tournament k=2 ·<br/>crossover 0.7 · mutation 0.05 · elitism 2"] -->|"θ per individual"| ENG["replicate() — fixed seed set<br/>(common random numbers)"]
    ENG --> FIT["fitness = mean stylized_facts_distance<br/>vs REAL_A (minimize)"]
    REAL_A --> FIT
    FIT --> GA
    GA -->|"on_generation callback"| LOGJ["generations.jsonl<br/>(CLI owns all I/O)"]
    GA -->|"best θ"| WF["walk_forward_check<br/>window B · fresh seeds"]
    WF --> RES["result.json — verdict:<br/>beats default out-of-sample?"]
    LOGJ --> APP["6_GA_Calibration.py<br/>$0, reads artifacts"]
    RES --> APP
```

**Exit criterion (M3, ROADMAP §5):** calibrated θ's out-of-sample fitness on window B is lower
than the tuned default θ's, under identical fresh holdout seeds. **Reported by the CLI, never
asserted in a test** (engine `AGENTS.md` invariant #7 — an honest NOT MET is a publishable
reading, not a red build).

**Non-goals, deferred deliberately:** PyGAD (ROADMAP §7: pure numpy, no new dependency); a numpy
mirror of `core/analytics` (006 D7 escape hatch — only if a measured run exceeds ~15 min); changing
`EngineParams` field defaults (the plan-006 tuned θ stays pinned — see D9); launching calibrations
from the app page (D10); wiring calibrated θ into `scripts/daily_run.py` or `engine-map` (a later
slice, once a winner exists and has been eyeballed in the playground).

---

## 2. The one decision that matters — the calibrator is pure; I/O lives at the caller

`ai/engine/AGENTS.md` forbids file/DB/service access inside the package, yet ROADMAP §7 requires
per-generation jsonl logging. Resolution: `calibrate()` is a pure function that (a) returns the
full list of `GenerationRecord`s in its result and (b) accepts an optional
`on_generation: Callable[[GenerationRecord], None]` callback. The CLI handler owns the filesystem:
its closure appends one JSON line per generation as it lands — streaming, so the dashboard can
watch a run mid-flight — and prints progress. The package keeps zero I/O; the callback is the
sanctioned seam and is documented as such in `ai/engine/AGENTS.md`.

---

## 3. Other design decisions

| # | Decision | Rationale |
| :-- | :-- | :-- |
| D1 | **Windows:** fetch `--window 550` closes; holdout **B = most recent `--holdout 150`**, calibration **A = the older remainder (~400)**. Guards: `window − holdout ≥ 200`, `holdout ≥ 60`. | A keeps the familiar 400-bar shape the tuned θ was verified on; B's ~149 returns clear `hill_tail_index`'s n≥50 floor with margin; B being the *most recent* segment makes the gate true walk-forward, not a random split. |
| D2 | **Common random numbers:** one fixed engine seed set `[engine_seed + k]` reused for *every* θ across *all* generations; holdout scoring uses the disjoint fresh set `[engine_seed + 10_000 + k]`; GA operators draw from `np.random.Generator(PCG64(ga_seed))`. | Fixed seeds make fitness a deterministic function of θ — fair θ-vs-θ comparison (variance reduction), full-run reproducibility, and a free fitness cache (D3). Fresh holdout seeds mean the gate tests generalization across *both* the data window and the noise realization — a θ that only wins on its training seeds fails honestly. |
| D3 | **Fitness cache** keyed on the rounded chromosome tuple, per `calibrate()` call. | With CRN, fitness is deterministic in θ; elites and duplicate offspring stop re-paying 10 engine runs each generation. |
| D4 | **Elitism = 2**: the two best individuals copy unchanged into the next generation. | ROADMAP pins tournament k=2 / 0.7 / 0.05 / pop 50 but is silent on elitism; pure tournament can lose the incumbent best. Elitism makes best-fitness monotone non-increasing — a *mechanic* tests can assert without asserting the science. |
| D5 | **Operators:** uniform crossover (per-gene 50/50) at rate 0.7; mutation per-gene p=0.05, gaussian σ = 0.10 × bounds width, clipped to `GeneSpec` bounds in the operator. Integer genes stay float in the genotype — `from_vector` rounds and the share-simplex validator repairs at phenotype time. | Uniform crossover mixes an unordered real vector better than single-point; bounds-width-scaled σ keeps one mutation rate meaningful across `trend_beta` (width 29.5) and `noise_sigma` (width 0.05); clipping keeps genotype ≈ phenotype with `from_vector` as the safety net and *only* θ constructor. |
| D6 | **Warm start:** individual 0 of generation 0 is `to_vector(EngineParams())`; the other 49 are uniform-random within bounds. | With elitism, the GA can never end worse than the tuned default in-sample; 49 random individuals + mutation prevent collapse onto the default. |
| D7 | **`evaluate_theta()` bypasses `realism()`:** the real report for window A is computed once per calibration; per-θ evaluation is `replicate()` → per-replication `compute_stylized_facts` → `stylized_facts_distance` → mean, plus mean per-metric contributions for the dashboard. | `realism()` recomputes the real fingerprint every call — 500×/generation of pure waste. `core/` stays untouched and stdlib. |
| D8 | **Artifacts:** `outputs/calibration/{symbol}_{YYYYMMDD_HHMMSS}/` with `generations.jsonl` (one `GenerationRecord.model_dump_json()` per line, appended live) and `result.json` (config, seeds, best θ, walk-forward report, verdict). The app globs the directory; a run dir without `result.json` renders as "in progress". | First jsonl in the repo — jsonl for the append-per-generation stream, plain json for the atomic verdict; directory-per-run mirrors `outputs/reports/{SYMBOL}/{DATE}/`. |
| D9 | **Winner consumption = `--params-file` on `engine-realism` only**; the page shows calibrated θ JSON in a copyable expander. `EngineParams` defaults untouched. | Re-baselining the pinned tuned defaults would silently move the ground under plans 006–008. A params file keeps calibrated θ an explicit, versionable artifact; adoption into daily runs is its own later decision. |
| D10 | **The page launches nothing** — CLI-only compute; the page reads artifacts and prints the exact `engine-calibrate` command to copy. | A calibration is minutes of blocking compute; Streamlit reruns the script per interaction and kills work on refresh. Keeps the page's honesty contract: $0, reads files only. |

---

## 4. Files

**GA core — `ai/engine/calibration/`** (new subpackage; **not** re-exported from
`ai/engine/__init__.py` — the M2 surface stays frozen; import path `ai.engine.calibration`)
- `genetic_calibrator.py`: `GAConfig`, `ThetaEvaluation`, `GenerationRecord`, `WalkForwardReport`,
  `CalibrationResult`, `GeneDelta`; `split_windows()`, `evaluate_theta()`, `calibrate()`,
  `walk_forward_check()`, `gene_deltas()`
- `__init__.py`: re-exports the public surface

**CLI — `main.py`** (extend)
- `engine-calibrate` subcommand (subparser + whitelist + dispatch + `handle_engine_calibrate_command`);
  reuses `_load_closes_from_provider` / `_load_closes_from_db`; jsonl closure; `result.json`;
  prints `Exit criterion (M3): … MET / NOT MET` + `Zero LLM calls`
- `--params-file` on `engine-realism` (D9)

**Charts — `app/components/charts.py`** (extend, stays repo-import-free)
- `ga_convergence()`, `fitness_comparison()`, `distance_contributions()` — existing validated
  palette only, `_empty_figure` fallbacks

**App — `app/calibration_service.py`** (new: `list_calibration_runs`, `load_generations`,
`load_result` — file reads only, no DB/LLM, `st.cache_data(ttl=30)`) +
**`app/pages/6_GA_Calibration.py`** (new: run selector → verdict badge → convergence →
in/out-of-sample comparison → contribution bars → gene-delta table → θ expander → CLI how-to)

**Tests** — `tests/unit_tests/engine/test_genetic_calibrator.py`,
`tests/unit_tests/engine/test_engine_calibrate_command.py`,
`tests/unit_tests/app/test_ga_charts.py` — mechanics only, never the science

**Docs** — `ai/engine/AGENTS.md` (calibration subpackage + callback seam), `docs/ROADMAP.md`,
`docs/README.md`, root `README.md`, `.claude/CLAUDE.md`, this file's status flip

No migration, no schema change, no new dependency.

---

## 5. Implementation order

1. This step-plan (own commit, repo convention)
2. `ai/engine/calibration/` + `test_genetic_calibrator.py` — the pure core lands fully tested
   before any I/O exists
3. `main.py` `engine-calibrate` + `--params-file` + `test_engine_calibrate_command.py`
4. First real calibration run (BTCUSDT, defaults) — runtime + first exit-criterion reading recorded below
5. `charts.py` GA builders + `test_ga_charts.py`
6. `app/calibration_service.py` + `app/pages/6_GA_Calibration.py`
7. Docs sweep + flip this status with live verification output

---

## 6. Verification

```bash
venv/Scripts/python.exe -m pytest tests/unit_tests -q
# Smoke calibration (~seconds): tiny run end-to-end, artifacts written
venv/Scripts/python.exe main.py engine-calibrate --symbol BTCUSDT --generations 3 --population 8 --replications 2 --steps 120
# Real calibration: the M3 exit-criterion reading
venv/Scripts/python.exe main.py engine-calibrate --symbol BTCUSDT
# Winner round-trip
venv/Scripts/python.exe main.py engine-realism --symbol BTCUSDT --params-file outputs/calibration/<run>/theta.json
venv/Scripts/python.exe -m streamlit run app/Home.py
```

Manual acceptance: page lists runs newest-first; convergence line falls; verdict badge matches
`result.json`; a run dir without `result.json` renders "in progress" without crashing; empty
`outputs/calibration/` shows a friendly empty state.

**Runtime estimate:** 50 θ × 10 reps × (~2–4 ms engine + ~2–5 ms stdlib stylized-facts) ≈ 2–5 s
per generation → 60 generations ≈ 2–5 min, less with the D3 cache. Measured at step 4 and recorded
below.

**Live result:** *(pending — filled at steps 4/7)*

**Risks.** (1) *stdlib fitness slower than estimated* — measure at step 4; only past ~15 min per
run invoke the 006 D7 escape hatch (numpy mirror pinned to `core` by an equality test) as a
follow-up slice. (2) *GA overfits window A / the fixed seed set* — mitigated by the disjoint
recent window B + fresh holdout seeds; NOT MET is an honest reading, not a failure of the slice.
(3) *Share-gene renormalization aliasing* — different genotypes mapping to one phenotype wastes
some evaluations; accepted, already documented on `EngineParams`. (4) *Windows paths* — `pathlib`
throughout; run-dir timestamps contain no colons.

---

## 7. What this unblocks

- **The M3 exit criterion** — "calibrated parameters beat hand-tuned defaults out-of-sample" is
  the credibility claim the M4 write-up quotes, with the dashboard as evidence.
- **Calibrated-θ adoption** — `--params-file` + the θ expander give `daily_run.py` / `engine-map`
  a concrete artifact to adopt in a later slice.
- **Per-symbol calibration** — the run directory is keyed by symbol; ETH/PAXG calibrations are a
  CLI flag away once wanted.

---

*For informational purposes only. Not financial advice.*
