# Plan 010 — Calibration Persistence + Daily Engine Verdict

> **Status:** ✅ Shipped 2026-07-25 · **Cost:** ~$0.005/day (one optional mapper call; $0 with `--no-llm`)
> **Type:** Roadmap slice — closes the two gaps left after M3: calibration results lived only as
> local files, and the calibrated θ fed nothing.
> **Depends on:** [plan 009](009-ga-calibration.md) (GA calibrator + artifacts), [plan 007](007-llm-parameter-mapper.md)
> (`signals_to_params(signals, base=...)`), [plan 006](006-population-engine.md) (engine, `replicate`),
> [plan 004](004-simulation-persistence.md) (append-only run-log pattern, cloned here).

---

## 1. Goal

Two workstreams, one slice:

- **WS-A** — an append-only **`calibration_runs`** table (clone of the `simulation_runs`
  guarantees) so every GA verdict is queryable and deploy-independent; the `engine-calibrate`
  CLI persists each finished run, a backfill script imports pre-existing run dirs, and the GA
  dashboard merges DB rows with the local file scan.
- **WS-B** — a **daily numeric-engine forecast**: the latest MET calibrated θ (fallback: tuned
  default, recorded honestly) + optional daily mapper tilt → 64 seeded replications → an
  agreement-fraction verdict persisted into the existing `simulation_runs` log under its own
  `engine_version` (`engine-numeric-v1`), so the track-record evaluator segments it for free.
  This is the $0 second track record next to the ~$0.035 LLM chain.

```mermaid
flowchart LR
    CAL["engine-calibrate CLI<br/>(plan 009)"] -->|result.json dict| REC["calibration_payload_to_record<br/>(pure, ai/chains)"]
    REC --> DB[("calibration_runs<br/>append-only, UUID PK")]
    BF["scripts/backfill_calibration_runs.py<br/>reads completed run dirs"] --> REC
    DB -->|"fetch_latest_met(symbol)"| FC["engine-forecast CLI /<br/>daily_run.py engine step"]
    MAP["EngineParameterMapperAgent<br/>run(context, base=θ)"] -->|tilted θ| FC
    FC -->|"replicate ×64 → derive_forecast"| ROW[("simulation_runs<br/>engine_version=engine-numeric-v1")]
    ROW --> EVAL["main.py evaluate --engine engine-numeric-v1"]
    DB --> PAGE["6_GA_Calibration.py<br/>DB ∪ file scan, run_dir dedupe"]
```

**Out of scope (user decision):** cron health/heartbeat work — the Task Scheduler job was fixed by
hand on 2026-07-24 (the July 20–23 gap was its symptom, and those days are honestly unrecoverable
under the no-backfill rule).

---

## 2. Design decisions

- **D1 — record built from the `result.json` dict, not `CalibrationResult`.**
  `CalibrationRunRecord` lives in `core/domain/calibration_record.py` (payload as plain `dict`;
  core may not import ai). The mapping `calibration_payload_to_record(payload, run_dir=...)` in
  `ai/chains/calibration_persistence.py` takes the same dict the CLI writes to disk — the backfill
  only has files, and file vs DB can never disagree. File artifacts stay primary: a DB outage
  never loses a finished GA run (`persist_calibration_run` warns and returns `None`).
- **D2 — scalar columns for queries, JSONB for the rest.** `verdict`, the four fitness numbers,
  window/holdout/seeds are columns; θ is `best_params` JSONB (an `EngineParams` dump — the 29-gene
  chromosome contract is pinned in `ai/engine/parameters.py`, never 29 columns); `run_dir` is the
  file↔DB join key (dashboard merge, backfill dedupe).
- **D3 — verdict derivation is pure math in `ai/engine/forecast.py`.** Zero I/O, zero LLM, and no
  `ai.ml` import: `threshold_pct` is passed in by the chain layer from
  `FeatureEngineer.DIRECTION_THRESHOLD` (single source of truth, no heavy dependency).
- **D4 — agreement fractions, not invented probabilities.** One engine step ≈ one daily bar (the
  realism convention). Per replication, cumulative return over horizon h; `p_up` = share above
  `+threshold`, `p_down` below `−threshold`; `direction = argmax`, ties → NEUTRAL;
  `confidence` = the winning share with `n_replications` as its explicit denominator. Short h=1,
  medium h=7, N=64, steps=30. Seeds are `int(YYYYMMDD) + k` — same date ⇒ same verdict.
  Pressures/herding come from engine-native quantities (capital-weighted state mix, excess
  demand); `dominant_emotion` carries the dominant *state name* — the engine has states, not
  emotions, and the row does not pretend otherwise. `capital_weighted_herding` stays `None`.
- **D5 — mapper ON by default in the daily flow (+$0.005/day).** Neutral signals on a symmetric θ
  produce near-NEUTRAL verdicts — honest but nearly information-free; the daily directional signal
  is the mapper's `directional_bias` tilt on the calibrated base.
  `EngineParameterMapperAgent.run(context, base=...)` threads the base through
  `signals_to_params(signals, base=base)`; the fallback returns the *base* (a bad LLM day never
  discards calibration). `--no-llm` / `--engine-no-llm` are the $0 paths.
- **D6 — `ENGINE_FORECAST_VERSION = "engine-numeric-v1"` and the Home-page pin.**
  `evaluate_track_record` defaults to the newest engine version present and Home showed
  `runs[-1]` — without a pin, the first numeric row would silently take over the flagship card
  with a 0-sample engine. Home now pins the card and its hit-rate to `SIMULATION_ENGINE_VERSION`
  (imported, not re-strung) and shows the numeric verdict as a secondary line with an
  agree/differ note. θ provenance (`theta_source`, `calibration_run_id`), signals and seeds ride
  in the payload — every forecast is reproducible from its own row.
- **D7 — daily_run status contract unchanged.** The engine step reports under `SYMBOL:engine`
  with the existing vocabulary (`ok/skipped/failed/ran-but-not-persisted`); exit 1 iff any status
  is not ok/skipped — a $0 step silently not running is a real failure. `--skip-if-exists`
  filters by the forecast engine_version; `--no-engine` disables the step; the step only runs
  when `--date` is today (the forecast is today-only by construction).
- **D8 — dashboard merge.** `app/calibration_service.py` stays file-only. Page 6 merges DB rows
  (via `app/services.py get_calibration_runs()`, NullPool + cache pattern) with the file scan,
  deduped on `run_dir`; DB wins for completed runs (its payload *is* the result.json content),
  file-only entries keep live in-progress runs visible, and the convergence chart renders only
  when a local `generations.jsonl` exists — generations are deliberately not persisted.

---

## 3. Deliverables

| Layer | Files |
| :-- | :-- |
| core | `core/domain/calibration_record.py` (new), `repositories.py` (`ICalibrationRepository` + 5 `IDataStore` methods), `unit_of_work.py` |
| infra | `models.py` `CalibrationORM`, `mappers/calibration_mapper.py` (new), `repositories.py` `CalibrationRepository`, `uow.py`, `store.py`, migration `20260725_0004_add_calibration_runs.py` |
| ai | `chains/calibration_persistence.py` (new), `chains/engine_forecast_chain.py` (new), `engine/forecast.py` (new, pure), `schemas/simulation/engine_forecast.py` (new), `agents/simulation/engine_mapper_agent.py` (`base` param) |
| CLI/scripts | `main.py` (`engine-forecast` subcommand; `engine-calibrate` persists), `scripts/backfill_calibration_runs.py` (new), `scripts/daily_run.py` (engine step, `--no-engine`, `--engine-no-llm`) |
| app | `services.py` (`get_calibration_runs`, `get_latest_met_calibration`), `Home.py` (D6 pin + numeric line), `pages/6_GA_Calibration.py` (D8 merge) |
| tests | `db_tests/test_calibration_repository.py`, `db_tests/test_db_schema.py` (+2), `simulation/test_calibration_persistence.py`, `engine/test_engine_forecast.py`, `engine/test_engine_forecast_chain.py`, `simulation/agents/test_engine_mapper_agent.py` (+2) |

Never asserted anywhere: MET/NOT MET, hit rates, or a forecast's directional correctness.

---

## 4. Verification (run log)

```bash
venv/Scripts/python.exe -m alembic upgrade head                                # applied: 20260725_0004
venv/Scripts/python.exe -m pytest tests/unit_tests/ -q                         # 443 passed (1 pre-existing live-API failure unrelated)
venv/Scripts/python.exe -m pytest tests/unit_tests/db_tests -q --run-db        # 16 passed vs real Supabase
venv/Scripts/python.exe scripts/backfill_calibration_runs.py --dry-run         # skips in-progress dirs correctly
venv/Scripts/python.exe main.py engine-forecast --symbol BTCUSDT --no-llm --no-persist   # verdict table, $0
venv/Scripts/python.exe scripts/daily_run.py --dry-run                         # engine step announced
```

## 5. Risks / honest notes

1. **Near-NEUTRAL verdicts on `--no-llm` days are correct output**, not a bug (D5).
2. **Only BTCUSDT has calibrations**; other symbols run `default-theta` and say so in the payload.
3. **1 step = 1 day is a convention** pinned in docstrings; revisit if the engine goes intraday.
4. The `calibration_runs` table can also be created by `DataStore.initialize()` (`create_all`);
   the alembic migration remains the canonical record.
5. The first daily engine rows start a 0-sample track record — `main.py evaluate --engine
   engine-numeric-v1` carries the same sample-size caveats as every other surface.
