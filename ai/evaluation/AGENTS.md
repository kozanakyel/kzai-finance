# AI Evaluation Guide

## Scope
The track-record evaluator (`track_record.py`) and the weekly digest builder (`weekly_digest.py`). No DB, no LLM, no external I/O — both score already-fetched rows handed to them by the caller.

Nothing here trains or runs a model. The XGBoost pipeline (`FeatureEngineer` + `ModelTrainer`) and the numeric population engine were removed 2026-08-15 (see `docs/notes/2026-08-14-reality-audit.md`), and this package was renamed `ai.ml` → `ai.evaluation` once the old name no longer described anything it did. The `ml_prediction` / `ml_confidence` columns and payload keys are gone from the database as well — do not reintroduce them or write code that reads them.

## Rules
1. **`DIRECTION_THRESHOLD_PCT` is the only tunable policy knob** — it lives in `track_record.py`, never in calling code. The evaluator and the weekly digest share it; a second threshold constant anywhere would silently score them on different labels.
2. **Never add DB or LLM calls here** — this module must remain pure in-memory computation. `evaluate_track_record` takes `list[SimulationRunRecord]` + `list[DailyPrice]`; the caller (`main.py evaluate`, the Streamlit page) owns the fetching.
3. **The evaluator never invents a rate.** Zero evaluated days means `hit_rate is None`, not `0.0` — a fabricated zero reads as "wrong every time" when the truth is "not yet scored". Same rule as `core/analytics`.
4. **Two policies exist to stop the number flattering itself** — one run per day (latest wins; the log is append-only and same-day runs *do* disagree), and baselines scored on the identical day set. Do not add a code path that reports a hit rate without them. Design notes: [docs/plans/005-track-record-evaluator.md](../../docs/plans/005-track-record-evaluator.md).
5. **The horizon must match the bias it scores.** `bias_field="short"` (`final_short_term_bias`, defined in the prompts as the next 1-2 daily closes) is judged at `horizon_days=1`; `bias_field="medium"` (`final_medium_term_bias`, ~1 week) at `horizon_days=7`. `weekly_digest.build_weekly_digest` adds a weekly *view* over `evaluate_track_record` — it must never introduce a second scoring rule, and the current week's medium calls stay pending (reported, not guessed) until they realize.
6. **A hit rate is unreadable without the spread of the verdict it scores.** `bias_variance` / `archetype_variance` on `TrackRecordReport` exist because a verdict stuck on one value scores the base rate of whatever it names and looks like skill. Never report a hit rate without them, and never "fix" a degenerate flag by widening the threshold that triggers it.
