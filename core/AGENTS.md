# Core Layer Guide

## Scope
Domain models, interfaces, enums, exceptions, and app settings — the single source of truth for the data shapes flowing through the pipeline. Zero external dependencies; no DB, no LLM, no I/O.

## Rules
1. **Pure Pydantic `BaseModel` only.** Never import SQLAlchemy, httpx, or any I/O library into this layer.
2. **Zero upward dependencies.** Never import from `ai/` or `infra/`. This layer is the base of the dependency graph.
3. **`.env` is read only via the `settings` singleton** (`core/config/settings.py`). Never scatter `os.getenv` calls elsewhere.
4. **`DailySentiment` scores default to `0.0` on purpose** — a neutral baseline, not a missing-data bug. Do not "fix" it.
5. **`DailyFeatures.next_day_direction` is `None` for the most recent row** — there is no future label yet. `FeatureEngineer.to_numpy()` filters these rows out; downstream code must tolerate the `None`.
6. **`MarketSnapshot.price_change_from_previous_close` is a `@property`** — compute it on read, never store or duplicate it.
7. **`DailyFinancialReport` is the single output contract** for the whole pipeline; downstream renderers accept only this type.
8. **Symbol normalization lives in `DailyReportRequest._normalize_symbol`** (strip + uppercase). Don't re-normalize elsewhere.
9. **Define domain models here first.** Any feature that changes system shape starts with a model in `core/domain/`, then wires into `ai/` and `infra/`.
10. **`core/analytics/` is `math` + pydantic only — no numpy.** It is imported by `infra/reporting` and (later) by the M2 engine and M3 calibrator; if the GA ever becomes fitness-bound, add a numpy mirror under `ai/engine/` and pin it to this implementation with an equality test. Do not relax rule 1 for speed.
11. **Analytics metrics are nullable by contract.** A window too short for a statistic returns `None` and is listed in `StylizedFactsReport.skipped_metrics` — never substitute a plausible-looking number. Zero-variance and tied-tail checks are *relative* (`RELATIVE_ZERO_TOLERANCE`), because floating-point residue on a constant series otherwise reads as a strong signal.

12. **Evaluation rates are nullable too.** `core/domain/evaluation.py` follows rule 11: an unmeasured hit rate or an empty calibration bucket is `None`, never `0.0`, and the counts of what was *excluded* (mismatched engine, superseded run, missing realized close) travel with the report rather than living in a log line. A reader cannot judge a hit rate without them.

## Analytics
`core/analytics/` holds the stylized-facts layer: `indicators.rsi_series` (the single Wilder RSI, delegated to by `ChartBuilder._compute_rsi`) and `stylized_facts` (log returns, excess kurtosis, ACF, Hill tail indices, herding, and `stylized_facts_distance`). That distance function is simultaneously the `metrics` CLI's drift score, the M2 engine's realism score and the M3 genetic calibrator's fitness — change it in one place only. Design notes and real BTC reference values: [docs/plans/001-stylized-facts-foundation.md](../docs/plans/001-stylized-facts-foundation.md).
