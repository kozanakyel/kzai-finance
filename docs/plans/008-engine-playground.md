# Plan 008 — Engine Playground Page (M2)

> **Status:** ✅ Complete (2026-07-25) — shipped with 9 chart tests (the first app-layer tests), live-verified both modes (§6) · **Cost:** $0 to browse and play; ~$0.005 per confirmed mapper click
> **Type:** Roadmap slice — Month 2 ([ROADMAP §5](../ROADMAP.md#5-roadmap--6-months): App v0.2 —
> "sliders → live numeric runs → population-state evolution + price paths + realism score")
> **Depends on:** [plan 006](006-population-engine.md) (engine + `EngineRunResult`, exit criterion MET),
> [plan 007](007-llm-parameter-mapper.md) (signals → θ tilt + `MappedEngineParams`)

---

## 1. Goal

Plans 006 and 007 built the machinery and deliberately made every DTO JSON-safe "for the plan 008
playground". This plan renders it: a new Streamlit page, `app/pages/5_Population_Engine.py`, where
the four mapper signals and a handful of θ dials drive the pure-numpy engine **live** — price paths,
capital-weighted crowd-state evolution, herding, and the realism score against the symbol's real
closes — at $0 and with zero LLM calls. One confirm-gated button (the page-4 pattern) spends the
single ~$0.005 mapper call and sets the sliders to today's LLM read, rationale included.

```mermaid
flowchart LR
    SL["Sidebar sliders<br/>4 signals + θ dials + shares"] --> SIG["EngineParameterSignals"]
    SL --> BASE["slider-θ base<br/>(EngineParams)"]
    SIG --> MAP["signals_to_params(signals, base)<br/>pure python, $0"]
    BASE --> MAP
    MAP --> ENG["replicate() — pure numpy<br/>st.cache_data (deterministic)"]
    ENG --> CH["price paths · state areas ·<br/>herding strip · realism vs real"]
    BTN["confirm-gated button<br/>1 LLM call ≈ $0.005"] --> AGT["EngineParameterMapperAgent"]
    AGT -->|"signals + rationale"| SL
```

**Exit criterion:** the page renders all four panels with neutral sliders showing an empty
gene-delta table and the default-θ realism reference (identity-at-neutral, visible); dragging any
slider re-simulates in ~1s at the default 3 replications; the paid button sets the sliders to
today's signals and shows the rationale; a page refresh resets everything; chart smoke tests green.

**Non-goals, re-deferred deliberately:** persisting engine runs and wiring the mapper into
`scripts/daily_run.py` (plan 007 D6 pointed here — the answer for now is *ephemeral*: the page
stores nothing, so there is no storage shape to decide and no recurring cost to review); capital
share sliders (population shares already demonstrate "who is the crowd"; six more sliders add
noise, not insight); the M3 GA (calibrates the baseline this page perturbs).

---

## 2. The one decision that matters — ephemeral, session-scoped

Nothing on this page is persisted. Slider state lives in Streamlit widgets, the one paid mapper
result lives in `st.session_state` (gone on refresh), and engine runs live in `st.cache_data`
(sound because the engine is deterministic in `(params, seed, steps)` — a cache hit *is* the run).
This keeps the append-only `simulation_runs` log untouched by playground noise, keeps the page's
honesty contract one sentence long ("nothing you do here is stored or scored"), and defers the
persistence/daily-runner decision to the slice that actually adds recurring cost.

---

## 3. Other design decisions

| # | Decision | Rationale |
| :-- | :-- | :-- |
| D1 | **Slider-θ is the base, signals are the tilt**: `signals_to_params(signals, base=slider_base)`. Both modes — hand-set sliders and the LLM's mapped signals — flow through one code path. | No second mapping to test; the plan 007 factors stay the single source of the tilt. |
| D2 | **Engine helpers live in a new `app/engine_service.py`**, not `app/services.py`. | `services.py`'s docstring promise — "the only DB touchpoint, none of them calls an LLM" — stays checkable in one file. The new module states its own contract: $0 deterministic engine runs + the one confirm-gated LLM action. |
| D3 | **`main.py`'s engine-map context helpers gain an optional injected `store`** (`store = store or DataStore()`, the `handle_simulation_command` pattern) instead of being duplicated in the app. | The bare `DataStore()` they construct today binds to the global pooled engine, which dies across Streamlit's per-interaction event loops (see `app/services.py` docstring). Injection reuses the exact CLI code path — same context, same semantics — with zero duplication. |
| D4 | **`charts.py` stays repo-import-free.** The page converts DTOs to plain lists before calling the three new builders; the 6-state color mapping is keyed by state *strings*. | The module is importable without Streamlit or the repo — which is exactly what makes it unit-testable (first app tests land with this plan). |
| D5 | **6-state palette is semantic, contrast-checked on `#0A2342`**: watching=NEUTRAL, accumulating=dim green `#1E8449` (3.3:1), fomo_buying=BULL, holding=muted blue `#3E8CCB` (4.4:1), exiting=dim red `#B5564C` (3.3:1), panic_selling=BEAR. | Buy-side greens, sell-side reds, inactive neutrals — the stacked area reads at a glance; quiet states are literally quieter colors. No eyeballed colors, per the charts.py header. |
| D6 | **Replications default to 3 on the page** (CLI reference uses 10; slider goes to 10). | ~Sub-second interaction beats statistical polish in a playground; the realism panel names the replication count so nobody mistakes it for the engine-realism report. |

---

## 4. Files

**Charts — `app/components/charts.py`** (extend)
- `STATE_COLORS` (D5) + `engine_price_paths()`, `state_fractions_area()`, `herding_strip()`

**Engine access — `app/engine_service.py`** (new)
- `run_engine_cached(params_json, seeds, steps)` / `realism_cached(...)` — `st.cache_data`, $0
- `run_llm_mapper_today(symbol, window)` — the one paid action, via `_run_with_fresh_store`

**Page — `app/pages/5_Population_Engine.py`** (new)

**CLI refactor — `main.py`** — `_load_prices_from_db`, `_load_engine_map_extras`,
`_build_engine_map_context` accept `store=None` (D3); behavior unchanged

**Tests — `tests/unit_tests/app/test_engine_charts.py`** (new, first app tests — charts.py only,
it imports no Streamlit)

**Docs** — `docs/ROADMAP.md` (§5/§6: playground shipped, page table), `docs/README.md` (plans
table + next step → M3 GA), root `README.md` (page table), `docs/VALUE_PROPOSITION_CANVAS.md`
("test my own assumptions" ✅), this file's status header

No migration, no schema change, no new dependency.

---

## 5. Implementation order

1. This step-plan (own commit, repo convention)
2. `main.py` store injection (D3) — `engine-map` CLI behavior byte-identical, existing tests green
3. `STATE_COLORS` + three chart builders + `tests/unit_tests/app/test_engine_charts.py`
4. `app/engine_service.py`
5. `app/pages/5_Population_Engine.py`
6. Docs sweep + flip this status with live verification output

---

## 6. Verification

```bash
venv/Scripts/python.exe -m pytest tests/unit_tests -q
venv/Scripts/python.exe -m pytest tests/unit_tests/app -q
# CLI regression — must behave exactly as before the store-injection refactor:
venv/Scripts/python.exe main.py engine-map --symbol BTCUSDT --signals "{\"crowd_excitement\": 0.8}"
venv/Scripts/python.exe -m streamlit run app/Home.py
```

Manual acceptance on the page:
1. Neutral sliders → empty gene-delta table ("exactly the plan-006 tuned θ"), realism distance
   equals the default-θ reference.
2. Excitement +0.8, shock 0.6 → the same 3 genes the plan-007 live run moved
   (`noise_sigma`, `imitation_strength`, `base_active_fraction`); ~1s re-simulation at 3
   replications; dragging back is instant (cache hit).
3. A θ dial move (herding_threshold down) shows in the delta table; the state area herds harder.
4. Paid path once: sliders jump to today's read, rationale shown, exactly 1 LLM call in logs;
   refresh resets everything; no new DB rows anywhere.

**Live result (2026-07-25, BTCUSDT, 107 stored closes, 3 replications, seeds 42–44):**

```
Tests: full suite 387 passed, 78 skipped (378 → 387: +9 chart tests)

Identity at neutral, visible: delta table empty, realism distance this-θ 5.6348
  == tuned-default reference 5.6348 (delta +0.0000).
  (Distance differs from the CLI's ~0.98 because the page's real reference is the
  107 stored DB closes, not the provider's 465 — same code, different window.)

$0 slider path — excitement +0.80, shock 0.60:
  Delta table populated; realism distance 3.5964 vs default 5.6348 (-2.0384) —
  the same honest asymmetry plan 007 recorded: a hand-set hype day moves sigma
  toward the real window. Dragging back to neutral is instant (cache hit).
  Reset button restores tuned defaults + clears the mapper result.

Paid path — 1 LLM call (gpt-5-mini class):
  Signals: excitement +0.15 · bias +0.10 · shock 0.00 · uncertainty 0.25
  Sliders jumped to the read (snapped to the 0.05 grid); rationale cited the
  actual payload numbers (sentiment 0.20, RSI 52.67, -1.42% 24h change, "no
  material catalyst" -> shock 0.0) and named both volatilities correctly.
  Page refresh: sliders back to neutral, rationale gone — ephemerality proven.
  No new DB rows (the page imports no persistence path).

CLI regression: engine-map --signals output identical post-refactor (imitation
  0.90 -> 1.00 under excitement +0.8, threshold tilt clipped at its bound).
```

**Risks.** (1) *Event-loop breakage on the mapper click* — the injected store + fresh NullPool
engine (D3) is the same fix `services.py` documents; the page never calls the CLI handler.
(2) *Programmatic slider set* — writing an instantiated widget's key mid-run raises
`StreamlitAPIException`; the mapper click writes the `sig_*` keys **then** `st.rerun()`, so the
write lands before the sliders re-instantiate. (3) *Cache growth* — a few MB per distinct
`(params, seeds, steps)` key, bounded by the 300s TTL.

---

## 7. What this unblocks

- **M3 GA** — the playground makes the plan 007 tilt factors and any candidate θ visually
  inspectable for free; the GA's winners can be eyeballed here before they become the baseline.
- **M4 report integration** — the page's signal → picture pipeline is the prototype for quoting
  "today's crowd state" in the daily report.
- **The parked persistence decision** — when a slice wants to store mapped runs, it now has a
  concrete surface showing what would be worth storing.

---

*For informational purposes only. Not financial advice.*
