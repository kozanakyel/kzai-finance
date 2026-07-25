# KZAI Finance — Documentation Hub

> This folder is the **source of truth for direction**: the vision, architecture, roadmap, business model, and the step-by-step plans we execute. Code lives in the repo; *why we build it and where it goes next* lives here.
> Everything here is a **living document** — we feed it new research, re-evaluate, and update as the project grows.

---

## 1. Index

| Document | What it holds | Read when |
| :-- | :-- | :-- |
| [ROADMAP.md](ROADMAP.md) | **Master doc** — context, target architecture, 6-month roadmap, Month-1 implementation detail, LLM cost policy, GA design, tests, and the idea backlog | You want the full picture or are about to implement |
| [VALUE_PROPOSITION_CANVAS.md](VALUE_PROPOSITION_CANVAS.md) | **Business/product** — visual value proposition canvas, fit tracker (what we cover / don't yet), product gates, 6-month KPIs | You're thinking about product, users, or monetization |
| [BUSINESS_EVALUATION_REPORT.md](BUSINESS_EVALUATION_REPORT.md) | **Business evaluation (living, 2026-07-25)** — post-plan-010 deep feature walkthrough, honest results reading (track record, first GA NOT MET), business-manager + customer-view evaluation, monza website PM review, market viability, expert/feedback channels | You want the current business picture, are preparing the M4 write-up, or need the delta vs the day-0 baseline |
| [MARKET_VIABILITY_REPORT.md](MARKET_VIABILITY_REPORT.md) | **Historical baseline (2026-07-01, superseded)** — the day-0 "gold or silver" viability assessment, kept unedited; §2 of the business evaluation scores the delta against it | You want to see what the evaluation said before plans 001–010 shipped |

| [plans/001-stylized-facts-foundation.md](plans/001-stylized-facts-foundation.md) | **Step-plan (shipped)** — `core/analytics` stylized-facts module, `metrics` CLI, provider audit, formulas + real BTC reference values | You're implementing M2/M3 and need the target statistics or the fitness function |
| [plans/002-market-impact-formula.md](plans/002-market-impact-formula.md) | **Decision record (shipped)** — `market_impact` corrected to `capital_share × confidence`; why `population_share` is not a factor, and how the aggregates shifted | You're touching personality weighting, population pressure, or the M2 engine's capital model |
| [plans/003-context-enrichment.md](plans/003-context-enrichment.md) | **Step-plan (shipped)** — WS4: RSI + regime stats in `SimulationContext`, herding measured by headcount *and* capital, ML echo fields on `SimulationResult` | You're touching the simulation context, herding, or about to build WS2 persistence |
| [plans/004-simulation-persistence.md](plans/004-simulation-persistence.md) | **Step-plan (shipped)** — WS2: the append-only `simulation_runs` log, and why it is *not* keyed by `(symbol, date)` like every other table | You're touching persistence, the track record, or about to build the WS3 evaluator |
| [plans/005-track-record-evaluator.md](plans/005-track-record-evaluator.md) | **Step-plan (shipped)** — WS3: the `evaluate` CLI, the three policies that keep a hit rate honest (engine segmentation, one run per day, baselines on one denominator), and the first real scored days | You're touching the evaluator, building the WS5 Track Record page, or quoting accuracy numbers anywhere |
| [plans/006-population-engine.md](plans/006-population-engine.md) | **Step-plan (shipped — exit criterion MET)** — M2: pure-numpy population engine (`ai/engine/`), representative agents with Pareto capital, template-generated Markov matrices, θ chromosome (`GENE_SPECS`), `engine-realism` CLI; fat tails + volatility clustering reproduced by the tuned default θ (§8: slow-regime mechanism, four-seed-base verification, known gaps for M3) | You're tuning the M2 engine, starting the M3 GA, or building the plan-008 playground page |
| [plans/007-llm-parameter-mapper.md](plans/007-llm-parameter-mapper.md) | **Step-plan (shipped)** — M2: the one daily LLM call that tilts the tuned θ from `SimulationContext` — four bounded signals, pure-python `signals_to_params()` mapping (identity at neutral, clipped to gene bounds), `engine-map` CLI with a $0 `--signals` bypass; live-verified both paths | You're wiring the plan-008 playground, tuning the tilt factors, or wondering how news reaches the numeric engine |
| [plans/008-engine-playground.md](plans/008-engine-playground.md) | **Step-plan (shipped)** — M2: the ephemeral Streamlit playground (`5_Population_Engine.py`) — signal + θ sliders drive the engine live through `signals_to_params()` ($0), one confirm-gated mapper call sets the sliders to today's read; persistence + daily-runner wiring deliberately re-deferred | You're touching the playground page, `app/engine_service.py`, or deciding whether mapped runs should ever be stored |
| [plans/009-ga-calibration.md](plans/009-ga-calibration.md) | **Step-plan (shipped)** — M3: the pure-numpy GA over the 29-gene θ (`ai/engine/calibration/`), common-random-number fitness, elitism + warm start, walk-forward gate on a disjoint recent holdout, `engine-calibrate` CLI (streams `generations.jsonl`, writes `theta.json` + `result.json`), `engine-realism --params-file`, and the `6_GA_Calibration.py` dashboard | You're touching the calibrator, judging the M3 exit criterion, or adopting a calibrated θ anywhere |

*Planned as the project grows (created on first use):*
- `notes/` — evaluations of new research notes (see workflow below).
- `plans/` — further numbered step-plans split out of the roadmap.

---

## 2. How we work with these docs

The roadmap is intentionally high-level. We execute it by slicing it into **small step-plans**, implementing one at a time, and folding lessons back into the docs.

```mermaid
flowchart LR
    N["📥 New research note<br/>(you bring it)"] --> E["🔎 Evaluate<br/>covered? / not? / worth adding?"]
    E --> U["✍️ Update docs<br/>ROADMAP backlog + CANVAS fit tracker"]
    U --> S["✂️ Split into a step-plan<br/>docs/plans/NNN-*.md"]
    S --> I["🛠️ Implement one step"]
    I --> V["✅ Verify (tests + cost policy)"]
    V --> R["📝 Update root README<br/>+ these docs with new direction"]
    R --> N
```

### 2.1 Research-note intake (what happens when you bring new notes)
For each new idea in a note we decide one of three:
- ✅ **Covered / can cover** — already in the plan, or a natural extension → note where.
- 🟡 **Worth adding** — fits the vision and dependencies are reachable → add to [ROADMAP §10 backlog](ROADMAP.md#10-idea-backlog--extension-points) and, if it changes fit, update the [canvas tracker](VALUE_PROPOSITION_CANVAS.md#4-fit-tracker--what-we-cover-what-we-dont-yet).
- ⬜ **Out of scope / not now** — record *why* so we don't relitigate it.

Nothing gets deleted silently; the backlog and fit tracker are the memory.

### 2.2 Step-plans
When a roadmap slice is ready to build, it becomes a short `plans/NNN-name.md` with: goal, exact files, reuse, tests, verification. Small enough to implement and verify in one focused pass. The roadmap stays the map; step-plans are the turn-by-turn directions.

### 2.3 After every implementation
- Run the verification for that step (tests stay LLM-mocked; live runs only per the [cost policy](ROADMAP.md#4-llm-cost-policy-hard-rules)).
- Update the **root `README.md`** with what shipped and any new direction.
- Update these docs (mark backlog items done, refresh the fit tracker / KPIs).

---

## 3. Conventions

- **Language:** English (matches the codebase and `AGENTS.md` files).
- **Diagrams:** Mermaid (renders natively on GitHub; VS Code needs the *Markdown Preview Mermaid Support* extension) + Markdown tables (render everywhere) so the docs stay readable even without Mermaid.
- **Naming:** descriptive, phase-agnostic top-level docs (`ROADMAP.md`, not `PHASE3_PLAN.md`) so they survive across phases; step-plans are numbered under `plans/`.
- **Not financial advice** footer on any business/analysis doc.

---

## 4. Status snapshot

| | |
| :-- | :-- |
| **Current phase** | Phase 3A **complete** — WS1 + WS4 + WS2 + WS3 + WS0 + WS5 all shipped (see [ROADMAP §6](ROADMAP.md#6-month-1-implementation-detail-phase-3a--app-v01)) |
| **Shipped** | Phase 1 (report pipeline) · Phase 2 (simulation engine) · **WS1 — `core/analytics` + `metrics` CLI** ([plan 001](plans/001-stylized-facts-foundation.md)) · **WS4 — context enrichment + herding** ([plan 003](plans/003-context-enrichment.md)) · **WS2 — append-only `simulation_runs` persistence** ([plan 004](plans/004-simulation-persistence.md)) · **WS3 — track-record evaluator + `evaluate` CLI** ([plan 005](plans/005-track-record-evaluator.md)) — branch `dev`, not yet merged to `main` |
| **Track record** | 9 runs stored (2026-07-13 → 07-24, gap 07-20 → 07-23 — runner wasn't scheduled; kept as an honest gap), engine `phase3a-ws4`; **6 scoreable days**, hit rate 50% vs XGBoost 16.7% / always-UP 16.7% / persistence 33.3%. Far below the 30-day credibility floor — a plumbing check, not a track record |
| **Automation** | **WS0 shipped** — `scripts/daily_run.py` runs the simulation daily and appends to the log (~$0.035/symbol/day). Pulled forward from M3 because the track record only grows with the calendar; backfilling is refused on purpose (Perplexity has no published-before filter, so past-date research leaks hindsight into sentiment) |
| **App** | **WS5 shipped** — `venv/Scripts/python.exe -m streamlit run app/Home.py`: Home + Simulation Dashboard + Track Record + Market Metrics (all $0, read persisted rows) + Run Simulation (the only paid page; today-only, confirm-gated) + Population Engine (plan 008 playground: $0 slider sandbox, one gated ~$0.005 mapper click) + GA Calibration (plan 009 dashboard: $0 artifact reader, live convergence, walk-forward verdict). Dark navy institutional theme; charts on a dataviz-validated color system |
| **Next concrete step** | Core-logic + demo scope is **complete** (M1 + M2 + M3). Deferred by decision (2026-07-25): AI trading bots in the engine, the simulation section in the PDF/MD report, public deploy + research write-up (M4 slices). Meanwhile the daily runner keeps growing the track record toward the 30-day credibility floor |
| **Last docs update** | 2026-07-25 — plan 009 **shipped** (M3 GA calibration: pure-numpy calibrator with walk-forward gate, `engine-calibrate` CLI streaming `generations.jsonl`, `engine-realism --params-file`, `6_GA_Calibration.py` dashboard; first full BTCUSDT run's verdict recorded in plan 009 §6). Earlier same day: plan 008 shipped (engine playground page) |
