# Plan 013 — Weekly review narrative + app honesty fixes

> **Status:** Complete (2026-08-01)
> **Scope:** the weekly report grows its narrative layer (one LLM call/week);
> the Streamlit app gets the honesty fixes the 2026-08-01 review surfaced; the
> superseded market viability report is removed by owner decision; a 21:00
> retry task guards the daily cron.

---

## 1. What shipped

### Weekly review narrative (`weekly-report --narrative`)

One new agent, not an agent fleet — everything else is reused:

| Piece | File | Role |
| :-- | :-- | :-- |
| Schema | `ai/schemas/reporting/weekly_review.py` | `WeeklyReview` — headline, week_reviewed, behavioral_story, next_week_outlook, watch_items, risk_note. Prose only; no numeric fields |
| Prompt | `ai/prompts/reporting/weekly_review_prompt.py` | Financial-expert + game-theorist persona. Hard rules: never invent a number, **name the misses**, pending stays pending, scenarios-not-predictions |
| Service | `ai/services/reporting/weekly_review_service.py` | Standard `execute(prompt)`; config `AI_SETTINGS.WEEKLY_REVIEW_CONFIG` (mini-class model) |
| Agent | `ai/agents/reporting/weekly_review_agent.py` | Never raises; deterministic template fallback flagged `fallback=True` |
| Chain | `ai/chains/weekly_report_chain.py` | `weekly_review_facts()` (pure) + `generate_weekly_review()` — digest numbers + the week's stored MM/GT calls per day + the latest full payload's scenarios/MM/GT as next-week material + latest sentiment explanation |
| CLI | `main.py weekly-report --narrative` | $0 without the flag; exactly one LLM call (~$0.01/week) with it. Review sections land in the console and the Markdown artifact |
| App page | `app/pages/8_Weekly_Report.py` | Live digest ($0: week metrics + day table, engine preference = LLM chain), one confirm-gated Generate button (the page's only paid action), inline rendering + PDF/MD download of every stored weekly report. `render_weekly_markdown()` moved into the chain so CLI and app share one formatter |
| PDF renderer | `infra/reporting/weekly_pdf_renderer.py` | Subclasses `CustomerPdfRenderer` (same navy theme/fonts/tables): week chips, day-by-day table, week-scoped scoring with baselines + credibility caveat, review prose. Pure reportlab, $0; written alongside the MD by both CLI and app. A $0 digest-only rerun never clobbers a narrative report already on disk |

Live-verified 2026-08-01 on week 07-25 → 07-31: the review named all three
misses by date, reported the failed 0.68 bear-trap call of 07-28 as failed,
kept the six medium-term calls pending, and framed next week as the stored
scenario weights with their invalidation conditions.

**Data honesty invariants (same as plans 005/011):** the LLM writes prose around
digest-computed figures; hit rates always ride with baselines + denominator +
the sub-30-day caveat; `n_days_without_run` (cron gaps) is explicitly distinct
from prediction misses.

### App fixes (from the 2026-08-01 app review)

1. **GA Calibration page**: the `fake:default` smoke run was default-selected
   and bannered "Exit criterion (M3) MET" with no hint of synthetic data. Now:
   synthetic runs are labeled "⚠ synthetic data" in the selector, get a warning
   banner instead of the MET success banner, the default selection prefers the
   newest **real-data** run, and the price-data source is always displayed.
2. **Home**: when the pinned `SIMULATION_ENGINE_VERSION` has no rows (every
   version bump creates this window), the fallback to another engine's run is
   now announced with a warning instead of silently presented as the flagship.
3. **Simulation Dashboard**: default run is the newest **LLM-chain** run (the
   page renders the full MM/GT payload; a numeric-forecast row forced the
   degraded scalar view). Run labels now include the engine version.
4. **Track Record page**: new short/medium verdict selector wired to plan 012's
   `bias_field` (horizon defaults follow the bias); the caption names which
   bias was scored.

### Operational

- **`KZAI-DailySim-Retry`** Windows task, daily 21:00, identical command —
  `--skip-if-exists` makes it a no-op when 18:05 succeeded and a rescue when it
  died silently (the unrecoverable 2026-07-27 gap).
- **`docs/MARKET_VIABILITY_REPORT.md` removed** by owner decision (2026-08-01),
  reversing the plan-011-era "supersede, don't delete" choice; the reversal is
  recorded in `BUSINESS_EVALUATION_REPORT.md` §11 and the text stays in git
  history (≤ `5b66a50`).

## 2. The weekly operating loop (now complete)

```text
daily (automatic, ~$0.04):  18:05 cron (+21:00 retry) → LLM chain + engine forecast rows
weekly (manual, ~$0.01):    main.py weekly-report --narrative
                              → digest scores the closed week (short@1d, medium@7d)
                              → expert review names hits/misses + next-week scenarios
                              → outputs/weekly/<SYMBOL>/week_<END>.md
```

## 3. Verification

- `pytest tests/unit_tests/` — 468 passed (new: `tests/unit_tests/reporting_tests/test_weekly_review.py`
  — facts quote payloads verbatim and flag gaps; agent falls back deterministically).
- Live: one narrative call (see §1); app pages re-verified in the browser after the fixes
  (GA page defaults to the real NOT-MET Binance run; Home announces its fallback).

*For informational purposes only. Not financial advice.*
