# Plan 012 — Weekly evaluation cadence + the fake-θ production fix

> **Status:** Complete (2026-08-01)
> **Scope:** zero new LLM spend. One bug fix, two engine-version bumps, explicit
> time horizons in the MM/GT prompts, medium-term (7-day) scoring, and a
> `weekly-report` digest command. Daily runs stay the data-collection backbone;
> the weekly digest becomes the evaluation cadence a customer actually reads.

---

## 1. Why this plan exists

Two findings from the 2026-08-01 DB evaluation (first week of the observation
window), one integrity bug and one design gap:

1. **The daily numeric forecast ran on fake-calibrated θ for its entire life.**
   `fetch_latest_met` filtered on `verdict == "MET"` only. The sole MET row in
   `calibration_runs` was the `source='fake:default'` smoke run (0.38 s, synthetic
   closes, run `335ac9b5`), so every `engine-numeric-v1` row (2026-07-25 → 07-31)
   adopted a θ that had never seen a real market. The only *real* calibration
   (Binance, 47 min) was honestly NOT MET — and badly overfit (in-sample 0.458 vs
   default 1.314; out-of-sample 75.9 vs default 37.9).
2. **"Short term" was never defined.** No prompt pinned a horizon; the LLM chose
   its own meaning each day, and the evaluator then judged `final_short_term_bias`
   against tomorrow's close. `final_medium_term_bias` was stored daily and never
   scored at all. Meanwhile the scenario prompt already works on an explicit
   ~7-day horizon and the numeric forecast already pins short = 1 step / medium =
   7 steps — the LLM chain was the odd one out.

## 2. What shipped

| Change | Where |
| :-- | :-- |
| `fetch_latest_met` excludes `source LIKE 'fake:%'` — a MET verdict earned on synthetic closes can never steer production again | `infra/db/repositories.py`; regression test in `tests/unit_tests/db_tests/test_calibration_repository.py` |
| `ENGINE_FORECAST_VERSION` → **`engine-numeric-v2`** — the θ basis changed (fake artifact → realism-tuned default), so v1's six rows are quarantined behind engine segmentation | `ai/chains/engine_forecast_chain.py` |
| Explicit horizons in the prompts: MM/GT `short_term_bias` = next 1–2 daily closes (~24–48 h); MM `long_term_bias` = next 1–2 weeks; GT `medium_term_risk` = ~1 week | `ai/prompts/simulation/market_maker_prompt.py`, `game_theory_prompt.py` |
| `SIMULATION_ENGINE_VERSION` → **`phase3b-horizons`** — the prompts changed, so earlier biases answered a fuzzier question and are segmented out | `ai/chains/financial_simulation_chain.py` |
| `evaluate_track_record(bias_field="short"|"medium")` + `TrackRecordReport.bias_field`; `evaluate --bias medium` defaults to a 7-day horizon | `ai/ml/track_record.py`, `core/domain/evaluation.py`, `main.py` |
| `weekly-report` CLI: 7-day digest (day rows with both biases, missed-day count, realized week move, week-scoped short@1d + medium@7d reports) + Markdown artifact under `outputs/weekly/<SYMBOL>/` | `main.py`, `ai/ml/weekly_digest.py` (pure, $0), DTOs in `core/domain/evaluation.py` |

## 3. The weekly process (the operating cadence from here)

- **Daily** (unchanged): the cron collects one LLM run + one numeric forecast
  (~$0.04/day). Daily scoring remains the statistical backbone — 30 weekly
  points would take 7 months; 30 daily points take a month.
- **Weekly** (new, manual or cron): `main.py weekly-report` scores the week that
  just closed. Short-term verdicts are judged day by day at 1 day; medium-term
  verdicts at 7 days, so *this* week's medium calls resolve in *next* week's
  digest and are printed as pending, never guessed. The digest reuses
  `evaluate_track_record` for every rate — it adds a view, not a second scoring
  rule.

## 4. Consequences accepted knowingly

- **Both track-record clocks restart** (engine segmentation): `phase3b-horizons`
  and `engine-numeric-v2` start accruing 2026-08-01. The old rows stay in the
  log and remain visible via `evaluate --engine phase3a-ws4` /
  `--engine engine-numeric-v1`; v1's numbers describe a fake-θ engine and must
  be labeled as such wherever quoted. Restarting now costs days; delaying costs
  more days — every fake-θ day was already unusable.
- **The 30-day credibility floor** for the new versions lands ~2026-08-31; the
  M4 gate's ≥60 LLM days ~early October.
- With no real MET calibration, the forecast base θ is the realism-tuned
  default — the honest state until a calibration passes walk-forward on real
  data (see plan 009's identifiability watch items).

## 5. Verification (all $0)

- `pytest tests/unit_tests/ml_service_tests/` — 28 passed (new: `bias_field`
  cases, weekly-digest windowing/pending/missed-day tests).
- `pytest tests/unit_tests/db_tests/test_calibration_repository.py --run-db` —
  10 passed against real Supabase, including the fake-source regression test.
- `main.py engine-forecast --no-llm --no-persist` → `Theta : default-theta`
  (was `calibration_run:335ac9b5`).
- `main.py evaluate --bias medium --engine phase3a-ws4` → 12 evaluated days at
  7d (33.3%; persistence 50.0% — no edge, honestly reported).
- `main.py weekly-report --engine phase3a-ws4` → week 2026-07-25 → 07-31: 6/7
  days (7/27 missed by the cron, disclosed), week move −2.47% DOWN, short-term
  40% on 5 days, 6 medium calls pending; Markdown written.

*For informational purposes only. Not financial advice.*
