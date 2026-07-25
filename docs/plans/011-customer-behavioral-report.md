# Plan 011 — Customer Behavioral Report (daily PDF · EN/TR/DE · one-click)

> **Status:** ✅ Shipped 2026-07-25 (core; live-run verification pending first paid generation) · **Cost:** ~$0.01/report (1 narrative call; +1 translation call for TR/DE; $0 to browse)
> **Type:** Roadmap slice — pulls the M4 item *"Report PDF simulation section"* forward and reshapes
> it as a standalone **customer-facing daily behavioral report** built entirely from DB records.
> **Depends on:** [plan 004](004-simulation-persistence.md) (`simulation_runs` payload = full
> `SimulationResult`), [plan 005](005-track-record-evaluator.md) (`evaluate_track_record`),
> [plan 010](010-calibration-persistence-daily-engine-verdict.md) (`calibration_runs`,
> `engine-numeric-v1` rows).

---

## 1. Goal

A Glassnode/Bloomberg-register daily PDF a customer can generate with one click from the
Streamlit demo, in English, Turkish, or German — **without running any engine or simulation**.
Every number comes from rows the daily pipeline already persisted; the only LLM spend is the
narrative that explains them (plus an optional translation pass).

```mermaid
flowchart LR
    DB[("Supabase<br/>simulation_runs · calibration_runs<br/>prices · sentiments")] --> BUNDLE["build_customer_bundle()<br/>pure DB reads, $0"]
    BUNDLE --> NARR["CustomerNarrativeAgent<br/>1 LLM call, EN canonical"]
    NARR -->|"en"| RPT["CustomerReport"]
    NARR -->|"tr / de"| TRANS["CustomerReportTranslationService<br/>1 LLM call, never raises"]
    TRANS --> RPT
    BUNDLE --> CHARTS["CustomerChartBuilder<br/>6 institutional PNGs"]
    CHARTS --> PDF["CustomerPdfRenderer<br/>Unicode fonts, glossary appendix"]
    RPT --> PDF
    PDF --> OUT["outputs/customer_reports/{SYMBOL}/{DATE}/report_{lang}.pdf"]
```

**Sections** (all data pre-computed in Python; LLM writes prose only):

1. Header band — symbol, date, verdict chips (LLM sim bias · numeric engine · XGBoost).
2. Executive summary (LLM).
3. Market overview — price/volume/RSI stats + chart + stored sentiment explanation (**reused**,
   never re-evaluated).
4. Behavioral simulation — population pressure + herding table, **market-maker table**
   (strategy, liquidity-hunt zone, crowded side, utility) and **game-theory table** (trap
   type + probability, dominant group, payoff summary, strategic interpretation) — these two are
   the centerpiece; scenario table with probabilities/targets/invalidations.
5. Numeric engine verdict — agreement fractions with explicit denominator (n=64), θ provenance
   (MET calibration date or tuned-default fallback, stated honestly).
6. GA calibration snapshot — calibrated vs default fitness, in-sample vs holdout, MET/NOT MET.
7. Track record — hit rate vs the three baselines on one denominator, exclusions listed,
   `MIN_CREDIBLE_SAMPLE` caveat rendered prominently when n < 30.
8. Observations & recommendations + risk/invalidation (LLM; recommendations are research
   observations, never signals — "not financial advice" on every page footer).
9. Glossary appendix — **static trilingual dictionary** (GA, ACF, fat tails, volatility
   clustering, herding, realized vs intraday vol, walk-forward holdout, agreement fraction,
   baselines…), rendering only terms that actually appear in the report.

## 2. Design decisions

- **D1 — DB-only assembly.** `build_customer_bundle(store, symbol)` reads: latest
  `simulation_runs` row with `engine_version == SIMULATION_ENGINE_VERSION` (payload →
  `SimulationResult` → market_pressure/market_maker/game_theory/scenarios), latest
  `engine-numeric-v1` row (payload → forecast dict), `fetch_latest_met_calibration`, ~90d
  prices, latest sentiment row, and `evaluate_track_record` for both engine versions.
  Anything missing stays `None` and is listed in `bundle.missing` — the report prints "not
  available" rather than a fallback number (nullable-stats rule).
- **D2 — one new agent/service pair, EN canonical.** `CustomerNarrativeAgent` →
  `CustomerNarrativeService.execute(prompt)` → `CustomerNarrative` schema (executive_summary,
  market_reading, simulation_reading, engine_reading, observations[], recommendations[],
  risk_note). The prompt receives the bundle's pre-computed figures as facts and **must not
  compute or invent numbers**. Config: `AI_SETTINGS.CUSTOMER_NARRATIVE_CONFIG`. Fallback on any
  exception: a deterministic template narrative built from the same figures, flagged
  `fallback=True` (agents never raise).
- **D3 — translation is post-hoc and reuses the proven pattern.** EN narrative is always
  generated first (canonical, archived); TR/DE get one extra call through
  `CustomerReportTranslationService`, which shares `TRANSLATION_SYSTEM_PROMPT` (preserve
  tickers/numbers/labels) and **never raises** — on failure the report ships in English with a
  warning line, mirroring `ReportTranslationService`. Static PDF chrome (section titles, table
  headers, disclaimers) and the glossary are per-language dicts — $0, no drift, reviewed once.
- **D4 — charts are deterministic matplotlib, institutional theme.**
  `CustomerChartBuilder` (navy/slate palette, light grid, source-and-date footer on every
  chart): (1) price+volume+Bollinger, (2) buy/sell pressure + herding history from stored
  simulation rows, (3) LLM-vs-engine daily verdict strip (last 14 days, agreement markers),
  (4) scenario probability bars, (5) sentiment dimensions (latest vs 7-day mean),
  (6) GA fitness grouped bars (calibrated vs default × in-sample vs holdout) with verdict badge.
  Charts render from bundle data only — no LLM, no network.
- **D5 — PDF renderer is a sibling, not a refactor.** `CustomerPdfRenderer` reuses the Unicode
  TTF registration from `pdf_renderer.py` (imported helper) and its style conventions but keeps
  its own layout; the Phase-1 renderer is untouched. Output:
  `outputs/customer_reports/{SYMBOL}/{DATE}/report_{lang}.pdf` + `manifest.json` + `charts/`.
- **D6 — surfaces.** CLI `main.py customer-report --symbol --language en|tr|de [--date]` (test +
  cron-able). Streamlit `app/pages/7_Customer_Report.py`: symbol + language selectors, cost line,
  one **confirm-gated** "Generate report" button (the page's only paid action, per the app cost
  policy), then a `st.download_button` for the PDF; previously generated PDFs under `outputs/`
  are listed and downloadable at $0.
- **D7 — honesty invariants carry over.** Any accuracy number renders with baselines,
  denominator, and exclusions (the track-record rule is repo law); the numeric-engine verdict
  always names its θ source; every simulation-derived section carries the existing disclaimers;
  the report footer names the source `run_id`s so a PDF is traceable to its rows.

## 3. Steps

1. `ai/schemas/reporting/customer_narrative.py` — `CustomerNarrative` (+ `fallback` flag).
2. `ai/prompts/reporting/customer_narrative_prompt.py` — system prompt + `build_customer_narrative_prompt(bundle_json)`.
3. `ai/services/reporting/customer_narrative_service.py` + `customer_report_translation_service.py`;
   `CUSTOMER_NARRATIVE_CONFIG` in `ai_settings.py`.
4. `ai/agents/reporting/customer_narrative_agent.py` — fallback template on exception.
5. `core/domain/customer_report.py` — bundle/report DTOs (payloads as plain dicts; core stays
   ai-free), `ai/chains/customer_report_chain.py` — `build_customer_bundle` + `generate_customer_report`.
6. `infra/reporting/customer_glossary.py` (terms + chrome strings ×3 languages),
   `customer_chart_builder.py`, `customer_pdf_renderer.py`.
7. `main.py` `customer-report` subcommand; `app/pages/7_Customer_Report.py`.
8. Unit tests: bundle assembly from constructed records, narrative agent fallback (service-level
   `AsyncMock`), translation never-raises, glossary term detection, chart+PDF smoke test to tmp.
9. Docs: this plan, ROADMAP row + M4 note, `CLAUDE.md` status block, `ai/services/reporting/AGENTS.md`,
   `ai/prompts/AGENTS.md` if needed.

## 4. Out of scope

Weekly aggregation (daily-only per user decision 2026-07-25); email delivery; persisting
generated reports to DB; public deploy; any engine or chain changes — this plan is read-side
only.
