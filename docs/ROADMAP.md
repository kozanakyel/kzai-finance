# KZAI Finance — Program Roadmap · Vision · Architecture · 6-Month Plan

> **Status:** Living document — the master reference for implementation and product direction (currently Phase 3; extends to later phases in place).
> **Created:** 2026-07-16 · **Horizon:** 6 months (Jul 2026 → Jan 2027)
> **Docs hub:** [docs/README.md](README.md) · **Business canvas:** [VALUE_PROPOSITION_CANVAS.md](VALUE_PROPOSITION_CANVAS.md)
> Extend this document as new ideas land (see [§10 Idea Backlog](#10-idea-backlog--extension-points)).

---

## 1. Context — why this plan exists

The research notes (Kamyab ABM article, behavioral finance + AI trading, Markov population matrices, GA calibration, Axtell ABM survey) converge on one principle:

> **A market simulation is only credible if it is statistically validated against real market data** (fat tails, volatility clustering, herding) — not just "predicts direction."

Verified code state (branch `dev`):

| Area | State |
| :-- | :-- |
| Phase 1 — report pipeline (price → news → sentiment → XGBoost → PDF/MD) | ✅ Complete, wired, tested |
| Phase 2 — simulation (scenario → 6 personalities → population → MM → GT → `SimulationResult`) | ✅ Complete, ~51 tests |
| Simulation persistence | ✅ **Shipped — append-only `simulation_runs` log; every run stores a `run_id` + full payload** ([plan 004](plans/004-simulation-persistence.md)) |
| Track-record evaluator | ✅ **Shipped — `main.py evaluate`; hit rate + calibration vs 3 baselines** ([plan 005](plans/005-track-record-evaluator.md)) |
| Simulation in report artifacts (PDF/MD/manifest) | ✅ **Shipped as a standalone customer report** — daily PDF (EN/TR/DE) from DB rows, $0 base + 1 narrative call; `main.py customer-report` + app page 7 ([plan 011](plans/011-customer-behavioral-report.md)); pulled forward from M4 d2 |
| `SimulationContext.rsi` + regime stats | ✅ **Shipped — populated from `core/analytics`; `market_stats` added** ([plan 003](plans/003-context-enrichment.md)) |
| Herding + ML echo fields | ✅ **Shipped — headcount *and* capital herding; `SimulationResult` is self-describing** ([plan 003](plans/003-context-enrichment.md)) |
| Statistical validation (stylized facts) | ✅ **Shipped — `core/analytics` + `main.py metrics`** ([plan 001](plans/001-stylized-facts-foundation.md)) |
| Numeric population engine (M2) | ✅ **Shipped — `ai/engine/` + `main.py engine-realism`; exit criterion (fat tails + clustering) MET with the realism-tuned default θ** ([plan 006](plans/006-population-engine.md) §8) |
| LLM parameter mapper (M2) | ✅ **Shipped — one daily call → four bounded signals → deterministic θ tilt; `main.py engine-map`, $0 `--signals` bypass** ([plan 007](plans/007-llm-parameter-mapper.md)) |
| GA calibration (M3) | ✅ **Shipped — `ai/engine/calibration/` GA (pure numpy, walk-forward gated) + `main.py engine-calibrate` + GA dashboard page; verdict per run in `outputs/calibration/`** ([plan 009](plans/009-ga-calibration.md)) |
| Calibration persistence + daily engine verdict | ✅ **Shipped — append-only `calibration_runs` table (+ backfill); daily $0 numeric forecast (`engine-forecast`, latest MET θ + mapper tilt, 64-replication agreement verdict) into `simulation_runs` as `engine-numeric-v1`; Home pinned to the LLM engine; GA page reads DB ∪ files** ([plan 010](plans/010-calibration-persistence-daily-engine-verdict.md)) |
| Daily newspaper (plan 014) | ✅ **Shipped 2026-08-01 — `NewspaperAgent` wired in at last: 6-source daily paper → 1-call distillation → per-day `daily_newspapers` table; per-archetype section slices in the personality prompts (engine `phase3c-newspaper`); cache-first/forward-only chain, `main.py newspaper`, daily_run `:paper` step (~$0.08/day), $0 app reader page** ([plan 014](plans/014-daily-newspaper.md)) |
| Known bugs | ✅ All closed: `MarketDirection` import; yfinance provider `TypeError` on every call; `market_impact` double-counted cohort size ([plan 002](plans/002-market-impact-formula.md)); docs claiming parallel MM/GT when the chain is sequential |

**Strategic decisions taken:**
1. **Research credibility first** — a verifiable track record and statistically validated engine are the moat; monetization follows proof.
2. **Metrics + validation layer is the foundation** (Month 1), then the Streamlit demo app.
3. **Streamlit app** is the demo/validation surface; FastAPI server and mobile app come later, gated on real demand.
4. **Genetic Algorithm is part of the architecture** — it calibrates the numeric engine's parameters against real BTC statistics.
5. **Strict LLM cost control** — tests fully mocked, mini-class models via `AI_SETTINGS`, browsing the app costs $0.

---

## 2. Target architecture

```mermaid
flowchart TB
    subgraph APP["app/ — Streamlit demo (NEW, Month 1)"]
        HOME["Home — latest verdict"]
        DASH["Simulation Dashboard"]
        TRACK["Track Record"]
        METR["Market Metrics"]
        RUNP["Run Simulation (only page that spends LLM money; today only)"]
        PLAY["Engine Playground (M2)"]
        GADASH["GA Dashboard (M3)"]
    end

    subgraph AI["ai/ — agents, chains, ML"]
        CHAIN["financial_simulation_chain"]
        AGENTS["simulation agents (LLM + zero-LLM)"]
        TR["ai/ml/track_record.py (NEW)"]
        ENGINE["ai/engine/population_engine.py (NEW, M2 — numpy, zero LLM)"]
        GA["ai/engine/calibration/genetic_calibrator.py (NEW, M3)"]
    end

    subgraph INFRA["infra/ — adapters"]
        DB[("Supabase: prices, news, sentiments, vectors + simulation_runs (NEW)")]
        LLM["LLM services (mini-class models via AI_SETTINGS)"]
        REPORTING["reporting: charts, MD, PDF"]
    end

    subgraph CORE["core/ — pure domain (pydantic + stdlib only)"]
        ANALYTICS["core/analytics (NEW): stylized_facts, indicators"]
        DOMAIN["domain entities, SimulationRunRecord (NEW), evaluation (NEW)"]
    end

    APP --> AI
    APP --> INFRA
    AI --> INFRA
    AI --> CORE
    INFRA --> CORE
```

**Layer rules (unchanged, non-negotiable):** `core` imports nothing external (pydantic only) · `infra → core` · `ai → core + infra` · **`app → ai + infra + core`, and nothing imports `app`** · prompts only in `ai/prompts/` · model names only via `AI_SETTINGS`.

---

## 3. Simulation data flow after Month 1

```mermaid
flowchart LR
    SNAP["MarketSnapshot<br/>prices + news + sentiment + ML prediction"] --> CTX["build_simulation_context<br/>NEW: + RSI + vol/kurtosis regime stats"]
    CTX --> SCN["ScenarioGeneratorAgent<br/>(LLM x1)"]
    SCN --> PERS["6x FinancialPersonalityAgent<br/>(LLM x6, parallel)"]
    PERS --> POP["PopulationSimulationAgent<br/>zero-LLM math<br/>NEW: herding intensity + direction"]
    POP --> MM["MarketMakerAgent (LLM x1)"]
    MM --> GT["GameTheoristAgent (LLM x1)"]
    GT --> REP["SimulationReportAgent<br/>zero-LLM weighted vote"]
    REP --> RES["SimulationResult<br/>NEW: echoes ml_prediction / ml_confidence / latest_price"]
    RES --> PERSIST[("simulation_runs table<br/>append-only run log")]
    PERSIST --> EVAL["main.py evaluate<br/>hit rate · calibration · baselines"]
    PERSIST --> APPV["Streamlit app<br/>(reads DB — $0 LLM)"]
    EVAL --> APPV
```

One full run = **9 LLM calls** on mini-class models (≈ cents). Everything downstream of the database is free.

---

## 4. LLM cost policy (hard rules)

1. **Tests never call real LLMs.** Unit + integration tests stay service-level mocked (`AsyncMock`) — zero cost. Live `tests/agent_tests/` run only manually.
2. **All model names via `AI_SETTINGS.*_CONFIG`** — mini-class models (gpt-5-mini pattern); Groq as cheap fallback. Never hardcode a model name.
3. **Verification budget: max 2 live simulation runs.**
4. **The Streamlit app reads persisted rows — browsing costs $0.** Only the explicit "Run simulation" button (with a visible cost estimate) can spend money.
5. **The M2 population engine and M3 GA are 100% numeric (numpy)** — thousands of runs, zero LLM cost. LLMs stay where they add unique value: news/sentiment interpretation, MM/GT reasoning, scenarios, report prose.

---

## 5. Roadmap — 6 months

```mermaid
gantt
    title KZAI Program (Jul 2026 - Jan 2027)
    dateFormat YYYY-MM-DD
    axisFormat %b %d

    section M1 Foundation
    Phase 3A metrics + persistence + evaluator   :a1, 2026-07-20, 14d
    Streamlit app v0.1 (4 pages)                 :a2, after a1, 14d

    section M2 Engine
    Numeric population engine (Markov + herding) :b1, after a2, 21d
    App v0.2 Engine Playground                   :b2, after b1, 7d

    section M3 Calibration
    GA calibrator + walk-forward validation      :c1, after b2, 18d
    Daily scheduled runs (cron)                  :c2, after b2, 5d
    App v0.3 GA dashboard                        :c3, after c1, 5d

    section M4 Demo and Gate
    AI trading bots + feedback loop round        :d1, after c3, 14d
    Report PDF simulation section                :d2, after c3, 7d
    App v1.0 + public deploy + write-up          :d3, after d1, 9d

    section M5-M6 Product
    Decision gate - API server / paid pilot      :e1, after d3, 28d
    Multi-asset + premium report pilot           :e2, after e1, 28d
```

### Month-by-month detail (assumes solo dev, ~10–15 focused hrs/week)

**Month 1 — Foundation + first demo** *(implementation detail in §6)*
Phase 3A (stylized-facts module, simulation persistence, track-record evaluator, context enrichment, fixes) + **Streamlit app v0.1**.
*Exit criterion:* run a simulation → row lands in `simulation_runs` → app shows population pressure, personalities, MM/GT, herding, scenarios, and track record on real data.

**Month 2 — Numeric population engine + playground** *(engine slice planned: [plan 006](plans/006-population-engine.md))*
`ai/engine/population_engine.py`: time-stepped, regime-gated Markov population matrices per personality (buyer states: watching/accumulating/fomo/holding/exiting; seller states incl. panic_sell), excess-demand price update `p_{t+1} = p_t(1 + a(D−S)) + δ` with **asymmetric up/down impact coefficients**, power-law capital distribution (Pareto α≈1.5), per-personality memory windows, dynamic market fraction, imitation-threshold herding. LLM's role: map today's news/sentiment into engine parameters (one cheap call) — never per-step decisions. **App v0.2:** playground with sliders (population/capital shares, herding threshold) → live numeric runs → animated population-state evolution + simulated price paths + realism score.
*Exit criterion:* engine reproduces fat tails + volatility clustering (excess kurtosis > 0, positive abs-return ACF at lags 1–20), realism score reported. ✅ **MET 2026-07-24** — realism-tuned default θ, verified on four independent seed bases; distance 1.53 → 1.01 ([plan 006](plans/006-population-engine.md) §8). The parameter mapper is also shipped ([plan 007](plans/007-llm-parameter-mapper.md) — `engine-map`), and the playground page is shipped ([plan 008](plans/008-engine-playground.md) — `5_Population_Engine.py`), completing M2.

**Month 3 — GA calibration + automation** *(architecture in §7; shipped: [plan 009](plans/009-ga-calibration.md))*
GA calibrates engine parameters (fitness = stylized-facts distance; walk-forward validation). ~~Daily scheduled simulation runs~~ — **pulled forward to M1, see §6 WS0**. **App v0.3:** GA convergence dashboard.
*Exit criterion:* calibrated parameters beat hand-tuned defaults out-of-sample; ≥30 days of automated track record. The calibrator, `engine-calibrate` CLI and dashboard page shipped 2026-07-25; the per-run verdict is reported honestly in each run's `result.json` (plan 009 §6 records the first reading).

**Observation window (2026-07-25 → M4 start) — build is paused on purpose**
Plan 010 closed the build backlog for the core-logic + demo scope. Until the data says otherwise,
the work is *watching*, not coding.

> **2026-08-01 correction ([plan 012](plans/012-weekly-evaluation-theta-fix.md)).** Week one of
> watching caught two integrity problems: (1) the daily engine forecast had adopted θ from a
> `fake:default` smoke calibration (the only MET row) — `fetch_latest_met` now excludes fake
> sources and `engine-numeric-v2` restarts that clock on the tuned default θ; (2) "short term"
> was never defined in the prompts — now pinned (short = next 1–2 daily closes, long = 1–2
> weeks), restarting the LLM clock as `phase3b-horizons`. The operating cadence is now: daily
> runs collect, **`main.py weekly-report` scores each closed week** (short@1d day by day,
> medium@7d resolving one week later). The 07-27 cron run died silently after start — that day
> is lost (no-backfill); a second scheduled attempt later in the evening is cheap insurance
> (`--skip-if-exists` makes it idempotent).

- **Two track records accrue daily** via `scripts/daily_run.py`: the LLM chain (`phase3a-ws4`,
  ~$0.035/day) and the numeric engine (`engine-numeric-v1`, ~$0.005/day with the mapper). First
  scoreable engine day lands 2026-07-26; the 30-day credibility floor for both is reached ~late
  August; the M4 gate wants ≥60 LLM days.
- **Watch items, in priority order:** (1) the cron actually firing every day — a missed day is
  unrecoverable (no-backfill rule); check `logs/daily_run.log` and the `SYMBOL:engine` statuses;
  (2) GA **identifiability** — rerun `engine-calibrate` with 3–5 different `--seed`s and compare
  θ's: genes that land all over the bounds (e.g. `imitation_strength` has ranged 0.007↔0.76) are
  not learnable from this fitness and should be reported as such, not tuned; (3) GA
  **plausibility** — calibrated population/capital shares that fit the statistics but break the
  narrative (a smoke run gave whales 27% of the population) argue for tighter, data-defensible
  gene bounds (the on-chain wealth-distribution backlog row); (4) **in-sample → out-of-sample
  degradation ratio** per run — the gate only checks "beats default", the ratio measures overfit.
- **Cheap optional levers, not gaps:** weekly `engine-calibrate` re-runs are manual for now
  (deliberate — observe stability first); adding ETHUSDT to the daily cron doubles data accrual
  for ~$0.04/day; the M4 research write-up can be drafted from the identifiability results
  without waiting for deploy.

**Month 4 — Differentiators + public demo + decision gate**
AI-trading-agent types as numeric bots in the engine (momentum, mean-reversion, liquidation hunter) + one human↔AI feedback-loop round; ~~simulation + track-record section in the PDF/MD report~~ — **pulled forward to the observation window as a standalone customer report, [plan 011](plans/011-customer-behavioral-report.md)**; **App v1.0** deployed to Streamlit Community Cloud; research write-up of validation results.
*Exit criterion + gate:* public demo live; decide API server / paid tier / mobile from real feedback and KPIs.

**Months 5–6 — Product (gated on M4 outcomes)** — see [§9](#9-business-evaluation--value-proposition-canvas--6-month-outlook).

**Risk buffer:** the M2 engine realism is the hardest scientific step. If stylized facts don't reproduce, spend M3 iterating on engine mechanics (the herding/imitation term is usually the key lever) and shift GA to M4, bots to M5. The app + track record still ship on schedule.

---

## 6. Month 1 implementation detail (Phase 3A + App v0.1)

### Workstream dependencies

All Month-1 workstreams are shipped: WS1, WS4, WS2, WS3, WS0 and WS5. The M2 numeric population engine is shipped with its realism criterion MET ([plan 006](plans/006-population-engine.md)), and the LLM parameter mapper ([plan 007](plans/007-llm-parameter-mapper.md)) and playground page ([plan 008](plans/008-engine-playground.md)) are shipped — M2 is complete. The M3 GA calibration ([plan 009](plans/009-ga-calibration.md)) is also shipped, closing the core-logic + demo scope; bots, the report PDF section and public deploy are the deferred M4 slices.

```mermaid
flowchart TD
    WS1["WS1 (done) — core/analytics<br/>stylized facts + RSI + fitness fn"] --> WS4["WS4 (done) — context enrichment<br/>RSI + market_stats + herding fields"]
    WS1 --> MET["metrics CLI command"]
    WS4 --> WS2["WS2 (done) — persistence<br/>simulation_runs table + repository"]
    WS2 --> WS3["WS3 (done) — evaluate CLI<br/>track record vs baselines"]
    WS2 --> WS0["WS0 (done) — daily cron<br/>scripts/daily_run.py · pulled fwd from M3"]
    WS0 -.->|"grows the sample<br/>the page reports"| WS5
    WS2 --> WS5["WS5 — Streamlit app v0.1"]
    WS3 --> WS5
    WS1 -.->|"fitness function reused"| GA3["M3 GA calibration"]
    WS1 -.->|"realism score reused"| ENG2["M2 population engine"]
```

### Design decisions (verified against code)

| # | Decision | Rationale |
| :-- | :-- | :-- |
| D1 | Metrics in `core/analytics/`, **pure stdlib** | `core/` has zero third-party deps except pydantic (verified); `infra/reporting` can reuse RSI (infra imports core, not ai) |
| D2 | Persistence = **append-only run log** (PK `run_id` UUID; `ON CONFLICT DO UPDATE` on run_id only) | LLM output is stochastic; overwriting a day's row rewrites history and destroys track-record credibility. Evaluator defaults to latest-run-per-day |
| D3 | Echo `ml_prediction`, `ml_confidence`, `latest_price` into `SimulationResult` | Enables simulation-vs-XGBoost comparison from self-describing rows |
| D4 | Realized-direction labels reuse `FeatureEngineer.DIRECTION_THRESHOLD` (= 1.0%, `ai/ml/feature_engineering.py:10`) | Single source of truth for UP/DOWN/NEUTRAL banding |
| D5 | Short-series guards: Hill `k = max(5, floor(n·0.05))`, `None` when `n < 50`; nullable tail/ACF metrics; fitness skips `None` | Daily windows are short; never fake a tail estimate |

### WS1 — Stylized-facts module (`core/analytics/`)

Create `core/analytics/{__init__,indicators,stylized_facts}.py`.

- `indicators.py`: move Wilder RSI verbatim from `ChartBuilder._compute_rsi` (`infra/reporting/chart_builder.py:72-95`) → `rsi_series()`, `latest_rsi()`; chart_builder delegates.
- `stylized_facts.py` (pure `math` + pydantic): `log_returns`, `mean_return`, `std_return`, `excess_kurtosis` = E[(r−μ)⁴]/σ⁴ − 3, `acf(series, lag)` + abs-return ACF at lags 1/5/10/20, `volatility_clustering_score`, `hill_tail_index(side="right"|"left")`, `herding_intensity = |D−S|/N`, `herding_direction = (D−S)/N`; `StylizedFactsReport(BaseModel)` with explicit nullable fields; `compute_stylized_facts(prices|returns, label)`; `DEFAULT_FITNESS_WEIGHTS`; **`stylized_facts_distance(model, real, weights)` = Kamyab GA fitness `Σ wᵢ(m_model,i − m_real,i)²`** + per-metric breakdown. Docstring states: this is the M3 GA objective and the M2 realism score.
- Update `core/AGENTS.md` (analytics = pure stdlib only).

### WS2 — Simulation persistence ✅ **Shipped** — [plan 004](plans/004-simulation-persistence.md)

Cloned the existing per-table pattern (PriceORM → mapper → repository → UoW → DataStore → migration):

1. `core/domain/simulation_record.py`: `SimulationRunRecord` — `run_id` UUID (default_factory), symbol, simulation_date, generated_at, `engine_version`, final biases + confidence, buy/sell/hold pressure, weighted_capital_flow, net_market_bias, dominant_emotion, herding fields, ml echo fields, `payload: dict` (full `SimulationResult.model_dump(mode="json")`).
2. `core/domain/repositories.py`: `ISimulationRepository` (`upsert_many`, `fetch_range`, `fetch_by_date` → **list** (multi-run days), `fetch_latest`, `fetch_all`, `delete_by_date`); `IDataStore` += `upsert_simulations`, `fetch_simulations`, `fetch_all_simulations`, `fetch_all_prices`.
3. `infra/db/models.py`: `SimulationORM`, table `simulation_runs` — UUID PK, extracted scalar columns, `payload JSONB`, **non-unique** index `(symbol, simulation_date)`. The non-uniqueness *is* the append-only guarantee; a test asserts it so a future "make it a composite PK like the others" refactor fails loudly.
4. `infra/db/mappers/simulation_mapper.py`; `SimulationRepository` in `infra/db/repositories.py` (mirrors `PriceRepository`); wired into `uow.py`, `unit_of_work.py`, `store.py`.
5. Migration `alembic/versions/20260719_0003_add_simulation_runs.py` (`down_revision="20260227_0002"`) — applied.
6. `simulation_result_to_record()` + `persist_simulation_result()` in `financial_simulation_chain.py`; persists after the chain completes (never during LLM calls) in `main.py::handle_simulation_command` + the `daily_report_chain.py` simulate branch; persistence failure returns `None` and warns, never crashes.
7. `tests/unit_tests/db_tests/test_db_schema.py` expected-table set updated.
8. **`SIMULATION_ENGINE_VERSION = "phase3a-ws4"`** (not the `"phase2-mvp"` placeholder above): WS4 changed the MM/GT prompts, so runs from before and after are not comparable and the evaluator must segment on it. Bump it whenever prompts or aggregation math change.

### WS3 — Track-record evaluator ✅ **Shipped** — [plan 005](plans/005-track-record-evaluator.md)

1. `core/domain/evaluation.py`: `TrackRecordReport` (+ `EvaluatedDay`, `BiasBreakdown`, `ConfidenceBucket`, `BaselineScores`, `MIN_CREDIBLE_SAMPLE`). Nullable by contract — zero evaluated days is `None`, never `0.0`.
2. `ai/ml/track_record.py` (pure in-memory, no DB/LLM): `evaluate_track_record(simulations, prices, horizon_days=1, threshold_pct=None, latest_run_only=True, engine_version=None, all_engines=False)` — bias map bullish→UP / bearish→DOWN / neutral→NEUTRAL; hit rate + directional hit rate (excludes realized-NEUTRAL days); calibration buckets [0–0.2)…[0.8–1.0]; baselines **on the identical evaluated day set**: XGBoost (echoed `ml_prediction`), always-UP, persistence (the move one horizon *before* the evaluated day; `persistence_n` reports its shortfall).
3. **Three policies keep the number honest:** newest `engine_version` only by default (WS4 prompts made earlier runs incomparable), one run per day (the append-only log's same-day runs *do* disagree — 2026-07-19 stored both `bullish` and `neutral`), and baselines on one denominator. The CLI prints a caveat below `MIN_CREDIBLE_SAMPLE` = 30 evaluated days.
4. `main.py`: `evaluate` subcommand (`--symbol --horizon --window --threshold --all-runs --engine --all-engines --json-out`); whitelist and dispatch extended alongside `metrics`.

**Cost-policy exception (recorded, not ignored).** §4 rule 3 budgets *max 2 live simulation runs*; WS3 spent **5** backfilling 2026-07-13 → 07-17 so the evaluator could be verified against a real multi-day set rather than a single row. The rule was written for WS2's one-off schema proof and is retained for future slices. Backfills must run **oldest first** — each run's 30-day window pulls uncached news/sentiment, and oldest-first pays that once.

### WS4 — Context enrichment + herding + fixes ✅ **Shipped** — [plan 003](plans/003-context-enrichment.md)

- `MarketPressureResult` += `herding_intensity`, `herding_direction` (both over archetype **counts**) and `capital_weighted_herding` (the same split weighted by `market_impact`); computed in `PopulationSimulationAgent._compute_aggregates` (now `@staticmethod`, reuses `core.analytics`; zero-LLM preserved; N=6 caveat documented in the schema). **Measuring both is the point** — headcount `+0.67` against capital `−0.20` is the crowd-vs-capital split a liquidity hunt feeds on; a capital-only definition would have duplicated `buy_pressure − sell_pressure`.
- `SimulationResult` += echo fields (D3), populated by `simulation_report_agent.py` from context.
- `SimulationContext` += `ContextMarketStats {realized_vol_pct, excess_kurtosis, n_observations, vol_regime}`; `build_simulation_context` populates `rsi = latest_rsi(closes)` + `market_stats` when ≥5 closes (regime buckets: <1.5% low / >4% high daily σ — provisional, M2 recalibrates). **`realized_vol_pct` (window σ) is not the existing `volatility` field (latest bar's intraday range)** — both prompts now name the distinction.
- MM/GT prompts read the new fields; their population-summary strings moved out of the agents into `ai/prompts/simulation/population_summary.py`. Personality prompts untouched — they already documented `rsi` and simply start receiving real values.
- **Doc fixes:** root `AGENTS.md` (remove stale `plan/` reference; MM→GT is sequential, not parallel — same fix in `ai/agents/simulation/AGENTS.md` and the chain docstring); update `ai/schemas/simulation/AGENTS.md`, `infra/db/AGENTS.md` (append-only rule), `ai/ml/AGENTS.md`, `.claude/CLAUDE.md`, `README.md` (new commands + app).

### WS0 — Daily scheduled runs ✅ **Shipped** *(pulled forward from M3)*

`scripts/daily_run.py` + a Windows Task Scheduler entry (`--help` prints the `schtasks` command).

**Why it moved.** The track record is the product's central claim, and it only grows with the
calendar — 30 credible days cannot be bought later at any price. Running from M1 instead of M3 puts
~60 forward-scored days on the board by the M4 launch gate instead of ~30.

**Why not just backfill.** Backfilling 60 days would cost ~$2 and take an afternoon, which is exactly
the trap. `build_news_user_prompt` sends only `{target_date, asset}` to Perplexity and
`PerplexityService` sets no `search_before_date_filter`, so researching a past date searches the web
*today* and returns articles written after the fact. That hindsight enters the sentiment feature and
inflates the hit rate — the one number this project exists to keep honest. Forward-only.

**Why Windows Task Scheduler and not GitHub Actions.** Only `BinanceProvider` supplies
`buy_sell_ratio`; yfinance and CCXT return `None` and `PriceAgent` substitutes `1.0`. Binance
geo-blocks US IPs and GH Actions runners are US-based, so a hosted cron would quietly write
`1.0`-ratio rows alongside the existing Binance ~0.5 rows and hand XGBoost an inconsistent feature
scale — the mixed-provider hazard already logged in §10. Revisit once that backlog row (provider-aware
`buy_sell_ratio`) is closed; until then the cron runs where Binance is reachable.

**Cost:** ~11 mini-class calls ≈ $0.035/symbol/day (~$1/month, one symbol) against the §4 KPI ceiling
of $5/month. `--skip-if-exists` guards the append-only log against paid duplicate runs; `--dry-run`
prints the estimate without spending.

### WS5 — Streamlit app v0.1 ✅ **Shipped**

`streamlit` + `plotly` added to `requirements.txt`. New top-level `app/` (nothing imports it):

```
app/
├── Home.py                        # latest run: bias verdict card, confidence, quick stats
├── pages/
│   ├── 1_Simulation_Dashboard.py  # flagship page
│   ├── 2_Track_Record.py
│   ├── 3_Market_Metrics.py
│   ├── 4_Run_Simulation.py        # the ONLY page that can spend LLM money (today only)
│   └── 5_Population_Engine.py     # M2 playground: sliders → pure-numpy engine live (plan 008)
├── components/charts.py           # plotly builders (gauges, donuts, bars, candles)
├── services.py                    # sync wrappers: asyncio.run(DataStore...) + @st.cache_data(ttl=300)
└── engine_service.py              # cached engine runs ($0) + the one confirm-gated mapper call
```

Page specs (creative but honest — every number comes from persisted data):

| Page | Content |
| :-- | :-- |
| **Simulation Dashboard** | Symbol/date selectors; buy/sell/hold donut + capital-flow arrow + dominant-emotion badge; **6 personality cards** (action color, confidence bar, market_impact, expandable reasoning) + confidence radar; **herding gauge** (direction −1..+1, intensity); **market maker panel** (bias chips, preferred strategy, liquidity hunt zone, crowded side); **game theorist panel** (trap type + probability bar, payoff summary, dominant group); **scenario probability bars**; disclaimer footer |
| **Track Record** | Cumulative hit-rate line; calibration chart (confidence bucket vs observed accuracy); grouped bars: simulation vs XGBoost vs always-UP vs persistence; candlestick with per-day bias markers (✓/✗ once realized) |
| **Market Metrics** | Recent-window vs full-history stylized-facts table; distance + per-metric breakdown; RSI + vol-regime badge (zero LLM) |
| **Run Simulation** | **Today only** — no date picker (backdated news research leaks hindsight, see WS0); cost estimate + duplicate-run warning + confirm gate; runs the chain, persists, re-reads the row, links to dashboard |
| **Population Engine** *(M2, [plan 008](plans/008-engine-playground.md))* | $0 sandbox: 4 signal sliders + θ dials + population shares drive `signals_to_params()` → the pure-numpy engine live; price-path spaghetti, capital-weighted state-evolution area, herding strip, realism score vs stored closes (with tuned-default reference); one confirm-gated ~$0.005 button maps today's context onto the sliders (rationale shown). Fully ephemeral — nothing persisted |

| **GA Calibration** *(M3, [plan 009](plans/009-ga-calibration.md))* | $0 artifact reader over `outputs/calibration/`: run selector (live runs refresh ~30s), walk-forward verdict badge (MET / NOT MET, published either way), convergence chart, calibrated-vs-default fitness on both windows, per-metric contribution bars, gene-delta table, copyable calibrated θ + `--params-file` usage. Launches nothing — a calibration is minutes of blocking compute, CLI-only |

Run: `venv/Scripts/python.exe -m streamlit run app/Home.py`.

**As built:** dark navy institutional theme (`.streamlit/config.toml`, matching the PDF brand); `app/components/charts.py` holds every plotly builder on one dataviz-validated color system (semantic bull/bear/neutral >= 3:1 on navy; the 4-slot categorical palette for the baselines bar passes lightness/chroma/CVD/contrast checks); `app/services.py` wraps the DB in per-call NullPool engines because Streamlit's rerun-per-interaction breaks pooled asyncpg connections across event loops (same pattern as `tests/conftest.py`); `list_symbols()` added to the simulation repository so selectors offer only symbols that have data.

---

## 7. GA calibration architecture (✅ built — [plan 009](plans/009-ga-calibration.md))

**Purpose (plain language):** the engine has ~15+ parameters (personality population/capital shares, Markov transition perturbations, reaction + price-impact coefficients, herding/imitation threshold, memory windows, noise σ). Hand-tuning cannot find a set whose *generated* market statistically matches the *real* one. The GA searches for it.

```mermaid
flowchart LR
    THETA["Parameter set θ<br/>(chromosome, bounded genes)"] --> ENG["Population engine (numpy)<br/>10 independent replications"]
    ENG --> MSTATS["StylizedFactsReport (model)"]
    REAL[("Real BTC prices<br/>calibration window A")] --> RSTATS["StylizedFactsReport (real)"]
    MSTATS --> FIT["fitness = stylized_facts_distance<br/>Σ wᵢ(m_model − m_real)²  →  minimize"]
    RSTATS --> FIT
    FIT --> OPS["GA operators<br/>tournament k=2 · crossover 0.7 · mutation 0.05 · pop 50"]
    OPS --> THETA
    FIT -->|best θ per generation| LOGJ["outputs/calibration/*.jsonl<br/>→ App GA dashboard"]
    THETA -->|final candidate| WF["Walk-forward check<br/>disjoint window B — reject if only wins in-sample"]
```

- Module: `ai/engine/calibration/genetic_calibrator.py` — **pure numpy, no new dependency** (PyGAD optional later).
- Fitness reuses WS1's `stylized_facts_distance` unchanged — built in Month 1.
- Cost: numeric engine ≈ ms per run → 50 × 10 × generations runs are free. **GA never touches LLMs.**

---

## 8. Tests & verification

**Tests (all zero-LLM):**
- `tests/unit_tests/analytics/` — kurtosis (precomputed expected values; n<4→None), ACF (alternating series → lag-1 ≈ −1; constant → None), Hill (deterministic Pareto α=2 grid → ≈2.0 ±0.5; n<50→None), herding cases, distance (identical→0; None skipped; w·Δ² sensitivity), RSI (constant-up→100; short input→None).
- `tests/unit_tests/simulation/` — extend `test_population_math.py` to call `_compute_aggregates` directly (herding + HOLD handling); new `test_context_enrichment.py`; schema-defaults tests.
- `tests/unit_tests/db_tests/test_simulation_repository.py` (real Supabase, random `T…USDT` symbol, cleanup in finally) — round-trip incl. `SimulationResult.model_validate(payload)`, idempotent re-upsert, two runs same date → both fetched / latest wins, range filter.
- `tests/unit_tests/ml_service_tests/test_track_record.py` (pure synthetic) — exact hit rates, per-bias counts, buckets, all 3 baselines, skip counting, horizon=2, latest-vs-all runs, threshold override.

**Verification (LLM budget: max 2 live runs):**

```bash
venv/Scripts/python.exe -m pytest tests/unit_tests/ -s                    # free (mocked)
venv/Scripts/python.exe -m pytest tests/integration_tests/simulation -s   # free (passes after PriceDirection fix)
venv/Scripts/python.exe -m alembic upgrade head
venv/Scripts/python.exe main.py metrics --symbol BTCUSDT --window 30      # free
venv/Scripts/python.exe main.py simulation --symbol BTCUSDT --date 2026-07-05   # LIVE RUN 1 — backdated, scoreable
venv/Scripts/python.exe main.py simulation --symbol BTCUSDT                     # LIVE RUN 2 — today; proves append-only
venv/Scripts/python.exe main.py evaluate --symbol BTCUSDT --horizon 1     # free
venv/Scripts/python.exe -m streamlit run app/Home.py                      # free — verify all 4 pages
```

---

## 9. Business evaluation — Value Proposition Canvas & 6-month outlook

> 📊 **Full visual version:** [VALUE_PROPOSITION_CANVAS.md](VALUE_PROPOSITION_CANVAS.md) — the same canvas rendered as diagrams + a fit-status tracker (what we cover / partially cover / don't cover yet). The summary below stays here for a single-file overview.

### 9.1 Positioning

Thousands of tools do `price + indicators + sentiment → prediction`. KZAI's moat is **behavioral market simulation**: who is positioned where, who gets trapped, what the market-maker incentive suggests — *explained, scored, and statistically validated*. No retail/prosumer crypto tool does this credibly. The academic ABM grounding (heterogeneous agents, herding, stylized-facts validation, GA calibration) is a defensibility layer competitors cannot copy-paste.

### 9.2 Value Proposition Canvas

**Customer profile — primary segment: serious retail / prosumer crypto traders & investors** (secondary, later: research desks, funds, exchanges via API).

| Customer **jobs** | Customer **pains** | Customer **gains** (desired) |
| :-- | :-- | :-- |
| Understand *why* the market moves, not just which way | Signal services are black boxes with no verifiable accuracy | Explainable insight: "who is doing what, and who gets trapped" |
| Avoid being the exit liquidity (bull/bear traps) | FOMO and panic cause their worst losses | Early warning on crowded trades and trap probability |
| Manage risk around news/volatility events | Sentiment tools are simplistic (positive=buy fails near resistance) | Context-aware interpretation (sentiment × market phase × positioning) |
| Get institutional-quality research without a Bloomberg budget | Information overload from feeds, influencers, dashboards | One daily, structured, cited report with clear invalidation conditions |
| Trust the tool they pay for | Everyone claims accuracy; no one shows a track record | Public, honest track record vs baselines |

**Value map — what KZAI offers.**

| Products & services | Pain relievers | Gain creators |
| :-- | :-- | :-- |
| Daily Bloomberg-style report (MD/PDF, cited) | Public track record with calibration + honest baselines (vs XGBoost, always-UP, persistence) — the anti-black-box | Herding gauge + trap probability + market-maker incentive view |
| Interactive simulation dashboard (population, MM, game theory, herding, scenarios) | Every claim carries an invalidation condition and risk warning | Statistically validated engine (fat tails, volatility clustering) — "realism score" no competitor shows |
| Track-record page (hit rate, calibration) | Scenario-based probabilities instead of one absolute prediction | Population playground: users test their own market assumptions (M2) |
| Population engine playground + GA-calibrated parameters (M2–M3) | Behavioral framing helps users recognize their own FOMO/panic patterns | Calibrated confidence scores users can actually size risk with |

**Fit check:** the strongest pain (no trust / no verifiable accuracy) is answered by the strongest differentiator (public validated track record) — which is exactly why Phase 3A comes first.

### 9.3 Product evolution gates

```mermaid
flowchart LR
    A["Streamlit demo<br/>M1–M4 · ~$0 cost"] -->|">20 engaged users<br/>or payment interest"| B["FastAPI AI server + auth + paid tier<br/>M5+ · small VPS"]
    B -->|"retention proven on web"| C["Mobile app<br/>React Native / Flutter on same API"]
    A -->|"validation results"| D["Research write-up / blog<br/>free marketing + credibility"]
```

Monetization experiments possible on Streamlit already: waitlist form, gated "premium report" page, Stripe payment link. **Sell simulation, research, and reports — never signals** ("not financial advice" everywhere).

### 9.4 Six-month business progress plan & KPIs

| Month | Business milestone | KPI targets |
| :-- | :-- | :-- |
| **M1** (Aug) | Foundation shipped; app demo-able to first testers | ≥10 persisted simulation days; app pages functional; LLM cost < $5/mo |
| **M2** (Sep) | Engine realism demonstrated; playground = shareable "wow" demo | Realism: kurtosis > 0 and positive abs-ACF reproduced; 5 external testers give feedback |
| **M3** (Oct) | Automation on; calibration beats hand-tuning; credibility assets forming | ≥30 automated track-record days; calibrated θ wins out-of-sample; GA dashboard live |
| **M4** (Nov) | **Public launch of demo + research write-up; decision gate** | Public app live; ≥60 track-record days; ≥25 demo users; documented hit rate vs baselines |
| **M5** (Dec) | If gate passed: FastAPI server + auth + premium-report waitlist pilot | ≥50 registered users OR ≥10 waitlist signups; uptime of daily runs > 95% |
| **M6** (Jan) | First revenue experiment + multi-asset expansion (ETH, PAXG already supported by pipeline) | First paying users OR pivot decision with documented learnings; 2–3 assets simulated daily |

**Standing risks & mitigations:** (1) *storytelling without validation* → solved by build order; (2) *endless engine-building without public artifact* → app ships Month 1, launch forced in M4; (3) *GA overfitting* → walk-forward gate in M3; (4) *LLM cost creep* → cost policy §4, KPI tracks $/month; (5) *solo-dev burnout* → each month has a shippable exit, plan degrades gracefully (§5 risk buffer).

---

## 10. Idea backlog — extension points

Parked ideas from the research notes, ordered by leverage. Add new ideas here; promote to the roadmap when a month opens up.

| Idea | Source note | Depends on | Notes |
| :-- | :-- | :-- | :-- |
| Strategy-switching agents (`current_strategy`, `strategy_fitness`, `switch_probability`, regime triggers) | Kamyab §7 / Extracted Q2 | Track record (3A) + engine (M2) | Fitness needs performance history — 3A provides it |
| Per-personality memory windows + EWMA trend expectation (β, T, α) | Kamyab §8–9 / Q3 | Engine (M2) | Cheap: ~10 lines per personality |
| On-chain wealth-distribution calibration (real whale concentration per asset) | Kamyab §24 / Q8 | Engine (M2) | Crypto advantage over equities — real capital-share data |
| Left+right Hill tails as pump/crash risk in reports | Kamyab §18 / Q5 | 3A | Trivial once WS1 exists |
| Human↔AI feedback-loop engine (multi-round reactions) | Behavioral-finance note, Idea 2 | Engine + bots (M4) | Named `FeedbackLoopSimulationEngine` in notes |
| Sentiment context interpreter (sentiment × phase × positioning) | Behavioral-finance note, Idea 5 | 3A context stats | Improves MM/GT prompts |
| Behavioral bias profile schema (loss_aversion, overconfidence, panic_threshold…) | Behavioral-finance note, Idea 3 | Engine (M2) | Becomes engine parameters — GA-calibratable. Taxonomy validated by the MS MSVA guide; biases now named in the personality prompts |
| Behavioral self-mirror — score a user's own recent decisions vs the 7-bias taxonomy (confirmation, loss aversion, overconfidence, recency, anchoring, herd, ambiguity aversion) | Morgan Stanley MSVA Behavioral Guide (r7) | App v0.1 (M1) | MS uses the taxonomy to route clients to a *human* advisor; KZAI turns it outward as a self-serve feature. The 6 personality agents already *encode* these biases — this reflects them back at the user |
| Guru/network herding (Tedeschi-style link rewiring) | Markov-chain note §4 | Engine (M2+) | Only if population matrices prove too coarse |
| Granger-causality diagnostics layer (herding → volatility, etc.) | Kamyab §34 | 30+ days of data | Validation/diagnostics, not signals |
| Interactive public "build your own market" tool as growth loop | Extracted Q7 | App v1.0 | The playground page grown into an acquisition channel |
| Multi-asset + cross-asset simulation | — | M6 | Pipeline already multi-asset (PAXG reports exist) |
| Provider-aware `buy_sell_ratio` (add `provider` to `DailyPrice` / a data-quality flag) | WS1 provider audit (plan 001) | 3A | Only Binance supplies the taker split; `PriceAgent` writes `1.0` otherwise while Binance writes ~0.5, so a mixed-provider `daily_prices` table feeds XGBoost an inconsistent feature scale |
| numpy mirror of `stylized_facts_distance` under `ai/engine/` | WS1 (plan 001) | M3, only if needed | `core/` stays pure stdlib. Add only if GA fitness becomes the bottleneck (50 individuals × 10 replications × N generations); pin it to the `core` implementation with an equality test |

> **Note intake — Morgan Stanley MSVA Behavioral Guide (r7), evaluated 2026-07-19:**
> ✅ **Covered** — the guide's seven biases (confirmation, loss aversion, overconfidence, recency, anchoring, herd mentality, ambiguity aversion) map cleanly onto the six personality archetypes; biases are now named with academic references (Prospect Theory 1981, Asch 1951) in `ai/prompts/simulation/personality_prompts.py` and the `ai/config/simulation_config.py` descriptions.
> 🟡 **Worth adding** — the *behavioral self-mirror* row above (turn the same taxonomy toward the user's own decisions).
> ⬜ **Out of scope** — MSVA is a *human* advisor product; its "consult an advisor" routing is not KZAI's model (we sell simulation/research, "not financial advice"). The DALBAR stat it cites (avg. investor 4.8% vs 8.8% benchmark over 30y) is a usable credibility reference for the track-record write-up (M4), with attribution.

---

*For informational purposes only. Not financial advice.*
