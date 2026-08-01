# AI ML Guide

## Scope
In-memory XGBoost pipeline (`FeatureEngineer` + `ModelTrainer`), the track-record evaluator (`track_record.py`) and the weekly digest builder (`weekly_digest.py`). No DB, no LLM, no external I/O. The model is trained fresh each pipeline run; the evaluator and digest score already-fetched rows handed to them by the caller.

## Rules
1. **No model persistence** — trained fresh each run. Do not add `model.save()` or pickle logic; the pipeline is intentionally stateless.
2. **Training requires ≥ 2 labeled rows AND ≥ 2 distinct classes.** The chain catches the resulting `ValueError` and returns a zero-confidence NEUTRAL prediction — keep that guard intact.
3. **The feature column order is fixed and index-sensitive** (XGBoost aligns by column position). `ModelTrainer.FEATURE_NAMES` is the single authority for both the order and the importance-dict keys — never reorder, and keep `ai/prompts` `FEATURE_LABELS` in sync with it.
4. **The most recent row has no label** (`next_day_direction = None`); `to_numpy()` filters it out for training and uses it as the prediction target. Don't assume every row is labeled.
5. **`DIRECTION_THRESHOLD` is the only tunable policy knob** — change it in `FeatureEngineer`, never in calling code. `track_record.evaluate_track_record` reuses it so the simulation and the XGBoost baseline are banded by the same rule; a second threshold constant anywhere would silently score them on different labels.
6. **Never add DB or LLM calls here** — this module must remain pure in-memory computation. `evaluate_track_record` takes `list[SimulationRunRecord]` + `list[DailyPrice]`; the caller (`main.py evaluate`, later the Streamlit page) owns the fetching.
7. **The evaluator never invents a rate.** Zero evaluated days means `hit_rate is None`, not `0.0` — a fabricated zero reads as "wrong every time" when the truth is "not yet scored". Same rule as `core/analytics`.
8. **Three policies exist to stop the number flattering itself** — engine segmentation (newest `engine_version` only), one run per day (latest wins; the log is append-only and same-day runs *do* disagree), and baselines scored on the identical day set. Do not add a code path that reports a hit rate without them. Design notes: [docs/plans/005-track-record-evaluator.md](../../docs/plans/005-track-record-evaluator.md).
9. **The horizon must match the bias it scores.** `bias_field="short"` (`final_short_term_bias`, defined in the prompts as the next 1-2 daily closes) is judged at `horizon_days=1`; `bias_field="medium"` (`final_medium_term_bias`, ~1 week) at `horizon_days=7`. `weekly_digest.build_weekly_digest` adds a weekly *view* over `evaluate_track_record` — it must never introduce a second scoring rule, and the current week's medium calls stay pending (reported, not guessed) until they realize.
