# AI ML Guide

## Scope
In-memory XGBoost pipeline (`FeatureEngineer` + `ModelTrainer`). No DB, no LLM, no external I/O. Trained fresh each pipeline run.

## Rules
1. **No model persistence** — trained fresh each run. Do not add `model.save()` or pickle logic; the pipeline is intentionally stateless.
2. **Training requires ≥ 2 labeled rows AND ≥ 2 distinct classes.** The chain catches the resulting `ValueError` and returns a zero-confidence NEUTRAL prediction — keep that guard intact.
3. **The feature column order is fixed and index-sensitive** (XGBoost aligns by column position). `ModelTrainer.FEATURE_NAMES` is the single authority for both the order and the importance-dict keys — never reorder, and keep `ai/prompts` `FEATURE_LABELS` in sync with it.
4. **The most recent row has no label** (`next_day_direction = None`); `to_numpy()` filters it out for training and uses it as the prediction target. Don't assume every row is labeled.
5. **`DIRECTION_THRESHOLD` is the only tunable policy knob** — change it in `FeatureEngineer`, never in calling code.
6. **Never add DB or LLM calls here** — this module must remain pure in-memory computation.
