# AI ML Guide

## Scope
In-memory machine learning pipeline. No DB, no LLM calls, no external I/O. Trained fresh each pipeline run.

## Files

### `feature_engineering.py` — FeatureEngineer
- `build_feature_matrix(prices, sentiments)` → `list[DailyFeatures]`
  - Inner-joins prices and sentiments on date
  - Computes `next_day_direction` label (UP/DOWN/NEUTRAL) using 1% threshold against next row's close
  - Most recent row has `next_day_direction = None` (no future label)
- `to_numpy(features)` → `(X: ndarray, y: ndarray, dates: list[date])`
  - Filters out rows where `next_day_direction is None`
  - Returns 10-column feature matrix + encoded label vector

**Fixed feature order** (index matters for XGBoost column alignment):
`[close, volume, price_change_pct, volatility, buy_sell_ratio, politics_sentiment, fed_sentiment, trader_sentiment, bitcoin_sentiment, overall_sentiment]`

**Direction threshold:** `FeatureEngineer.DIRECTION_THRESHOLD = 1.0` (1% move). Adjust only here.

### `trainer.py` — ModelTrainer
- `train_and_predict(X, y, latest_features)` → `PredictionResult`
  - Trains `XGBClassifier` (50 estimators, max_depth=3, lr=0.1) on full labeled history
  - Predicts on `latest_features` (most recent row, no label needed)
  - Returns direction, confidence (probability of predicted class), feature importance dict

**`ModelTrainer.FEATURE_NAMES`** — canonical list of 10 feature names; used for importance dict keys.

## Rules
1. No model persistence — trained fresh each run; do not add `model.save()` or pickle logic.
2. Training requires: ≥ 2 labeled rows AND ≥ 2 distinct classes. Chain catches `ValueError` and returns zero-confidence NEUTRAL.
3. Feature column order is fixed — never reorder; `FEATURE_NAMES` is the authority.
4. Never add DB or LLM calls here; this module must remain pure in-memory computation.
5. `DIRECTION_THRESHOLD` is the only tunable policy knob; change it in `FeatureEngineer`, not in calling code.
