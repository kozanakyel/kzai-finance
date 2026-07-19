# Plan 005 — Track-Record Evaluator (WS3)

> **Status:** ✅ Shipped · **Date:** 2026-07-19 · **Cost:** 5 live simulation runs (backfill)
> **Type:** Roadmap slice — Phase 3A, Month 1, WS3 ([ROADMAP §6](../ROADMAP.md#ws3--track-record-evaluator))

---

## 1. Goal

WS2 gave the simulation a memory; nothing yet **scored** it. The product could say what it
predicted, not whether it was right. [ROADMAP §9.2](../ROADMAP.md#92-value-proposition-canvas) names
*"everyone claims accuracy; no one shows a track record"* as the strongest customer pain — and the
answer to it cannot be a bare hit rate. A hit rate on its own is marketing. Next to the baselines it
has to beat, and the sample size it was measured on, it becomes information.

`main.py evaluate` now reads persisted runs and reports both.

---

## 2. The three policies (the ones that matter)

Every one of these exists to stop the headline number from flattering itself. They are not
configuration niceties; without them the evaluator would be the black box the product exists to be
an alternative to.

| Policy | Default | Why |
| :-- | :-- | :-- |
| **Engine segmentation** | score only the newest `engine_version` present | WS4 rewrote the MM/GT prompts, so pre- and post-WS4 runs are not comparable. `--engine X` pins a version; `--all-engines` mixes them and prints a warning. The excluded count is always shown. |
| **One run per day** | latest run wins | The log is append-only and same-day runs **really do disagree** — 2026-07-19 stored `bullish` and `neutral`. Scoring both lets a day vote twice. "Latest" is the honest *what we published last*. `--all-runs` overrides. |
| **Baselines on the identical day set** | always on | XGBoost, always-UP and persistence are scored over exactly the days the simulation was scored on. A baseline on a different denominator is not a comparison. |

---

## 3. Other design decisions

| # | Decision | Rationale |
| :-- | :-- | :-- |
| E2 | Realized direction anchors on the **DB close for `simulation_date`**, vs the close `horizon` days later. Falls back to the row's `latest_price` only if that date has no price row. | Reuses the same close-to-close basis as `FeatureEngineer`, so the simulation and the XGBoost baseline are judged on identical labels. `latest_price` is what the run *saw*, which may be intraday. |
| E3 | Banding reuses `FeatureEngineer.DIRECTION_THRESHOLD` (1.0%), overridable via `--threshold` | Roadmap D4 — one source of truth for UP/DOWN/NEUTRAL. A second constant would silently score simulation and ML on different labels. |
| E5 | `ai/ml/track_record.py` is **pure in-memory** — takes records + prices, no DB/LLM I/O | Testable on synthetic fixtures at zero cost, and reusable verbatim by the WS5 Streamlit page. The caller owns fetching. |
| E6 | `core/domain/evaluation.py` is pydantic + stdlib, no numpy | `core/` layer rule. Every statistic here is counting and division. |
| E7 | **Nullable, never invented** | Zero evaluated days → `hit_rate is None`, not `0.0`. A fabricated zero reads as "wrong every time" when the truth is "not yet scored", and empty calibration buckets reporting `0.0` would bend the curve toward a lie. |
| E8 | **Directional hit rate excludes realized-NEUTRAL days** | A flat stretch otherwise flatters a permanently-neutral forecaster. Both figures are reported side by side with their own denominators. |
| E9 | **Persistence baseline compares against the move one horizon *before* the evaluated day** | The standard naive forecast ("the next move repeats the last one"). It needs a prior close, so it can cover fewer days than the others — `persistence_n` reports the shortfall rather than absorbing it. |
| E10 | CLI prints a **sample-size caveat below 30 evaluated days** (`MIN_CREDIBLE_SAMPLE`) | Six days is not a track record. No screenshot of this output should be mistakable for one. |

---

## 4. Files

**Domain (`core/`)**
- `core/domain/evaluation.py` (new) — `TrackRecordReport`, `EvaluatedDay`, `BiasBreakdown`,
  `ConfidenceBucket`, `BaselineScores`, `CONFIDENCE_BUCKET_EDGES`, `MIN_CREDIBLE_SAMPLE`

**AI**
- `ai/ml/track_record.py` (new) — `evaluate_track_record()`, `band_direction()`, `_score_baselines()`

**CLI**
- `main.py` — `evaluate` subcommand, `handle_evaluate_command`, whitelist + dispatch entries

**Docs** — `ai/ml/AGENTS.md` (rules 5–8), `core/AGENTS.md` (rule 12), `README.md`, `ROADMAP.md`, `docs/README.md`

Read paths were already wired by WS2: `DataStore.fetch_all_simulations` + `fetch_all_prices`.
No migration, no schema change — WS2 stored everything WS3 needs, including the echoed
`ml_prediction` that *is* the XGBoost baseline column.

---

## 5. Tests

`tests/unit_tests/ml_service_tests/test_track_record.py` (new, 20 — pure synthetic, zero cost):
exact hit rates on a hand-countable 6-day fixture; per-bias breakdown; calibration placement,
the closed top bucket (confidence 1.0), and empty buckets → `None`/`n=0`; all three baselines on one
denominator; persistence skip counted; `horizon=2`; threshold override rebanding the same move;
latest-run vs `--all-runs` on a **disagreeing same-day pair modelled on the real 2026-07-19 rows**;
engine segmentation (default / pinned / mixed); missing realized close skipped and counted;
`latest_price` anchor fallback; empty input → `None` not `0.0`; banding boundary parametrization.

`286 passed, 49 skipped` (`tests/unit_tests/` with `--run-db`).

---

## 6. Verification

**Backfill — the only spend.** 5 runs, oldest first:

```bash
venv/Scripts/python.exe main.py simulation --symbol BTCUSDT --date 2026-07-13   # ... through 07-17
```

**Cost note.** Each run is 9 LLM calls *plus* whatever its 30-day window is missing from cache. The
cache covered 06-19 → 07-19, so 07-13's window was short 6 days of news+sentiment. Running **oldest
first** paid that once; 07-14 → 07-17 then found everything cached. Newest-first would have re-fetched
repeatedly — the same trap [plan 004 §6](004-simulation-persistence.md) hit when it moved its
backdated run off 07-05.

**Live result** (`main.py evaluate --symbol BTCUSDT --horizon 1`):

```
Runs available: 8   Excluded (engine): 0   Superseded: 1   Not yet scoreable: 1   Evaluated: 6
Hit rate             : 50.0%  (6 days)
Directional hit rate : 50.0%  (2 days, realized-NEUTRAL excluded)
Baselines — XGBoost 16.7% · Always UP 16.7% · Persistence 33.3% (6 days)
```

| Date | predicted | realized | move | conf | hit |
| :-- | :-- | :-- | --: | --: | :-- |
| 2026-07-13 | UP | UP | +3.80% | 85% | ✅ |
| 2026-07-14 | UP | NEUTRAL | +0.61% | 57% | ❌ |
| 2026-07-15 | NEUTRAL | DOWN | −1.31% | 4% | ❌ |
| 2026-07-16 | NEUTRAL | NEUTRAL | +0.01% | 5% | ✅ |
| 2026-07-17 | NEUTRAL | NEUTRAL | +0.89% | 5% | ✅ |
| 2026-07-18 | UP | NEUTRAL | −0.19% | 47% | ❌ |

Provenance is exactly as designed: 1 superseded (the duplicate 2026-07-19 run), 1 not yet scoreable
(2026-07-19 needs 07-20's close). `--all-runs` moves that superseded run into *not scoreable* — 8
available, 0 superseded, 2 unscoreable, the same 6 evaluated days.

**What the numbers say — and don't.** 50% over six days is noise, and the CLI says so. Two honest
observations survive anyway: the engine beat all three baselines on this window, and the one
high-confidence call (85% on 07-13) was the one it got right while the two ~5%-confidence neutral
calls also landed — early, unweighted evidence that confidence is not random. Six days cannot
support more than that sentence.

---

## 7. What this unblocks

- **WS5** — the Track Record page renders `TrackRecordReport` directly; `--json-out` already emits
  the exact shape, `days[]` included for the per-day ✓/✗ candlestick markers.
- **M3** — scheduled daily runs grow `n_evaluated` toward the 30-day credibility floor without
  supervision. The evaluator needs no change to benefit.
- **M4** — the research write-up quotes this table once the sample is real.

---

*For informational purposes only. Not financial advice.*
