# Plan 003 — Simulation Context Enrichment + Herding (WS4)

> **Status:** ✅ Shipped · **Date:** 2026-07-19 · **Cost:** $0.00 (zero LLM calls)
> **Type:** Roadmap slice — Phase 3A, Month 1, WS4 ([ROADMAP §6](../ROADMAP.md#ws4--context-enrichment--herding--fixes))
> **Changes simulation output.** MM/GT prompts now receive RSI, regime stats and herding, so
> results after this date are not directly comparable with earlier ones.

---

## 1. Goal

WS1 shipped `core/analytics` — stylized facts, Wilder RSI, herding formulas, the GA fitness
function — and nothing in the simulation pipeline consumed any of it. WS4 wires it in, and makes
`SimulationResult` self-describing so WS2 can persist it and WS3 can score it.

Dependency position: **WS1 → WS4 → WS2 → WS3 → WS5**.

---

## 2. The three gaps this closes

**1. `SimulationContext.rsi` was declared and never populated.** The field has existed since
Phase 2 (`ai/schemas/simulation/simulation_context.py`). Five of the six personality prompts read
it — `personality_prompts.py` even says *"May be null -> ignore it, never guess a value"* — so
every archetype was being handed a null and correctly ignoring its own technical anchor. The
methodical investor's entire rule 1 (*"Oversold (rsi < 35) … -> moderate BUY"*) was unreachable.

**2. No herding measure.** `herding_intensity()` / `herding_direction()` were written in WS1 for
exactly this and had no caller. The market maker's "crowded side" and the game theorist's "trapped
side" were being inferred from buy/sell percentages alone.

**3. `SimulationResult` was not self-describing.** No `ml_prediction` / `ml_confidence` /
`latest_price`. WS2 stores this object as a JSONB payload; without the echoes, a stored row cannot
be scored against the XGBoost baseline without rejoining the price and prediction tables.

---

## 3. Design decisions

### D1 — Herding is measured twice: by headcount and by capital

| Field | Definition | Source |
| :-- | :-- | :-- |
| `herding_intensity` | `\|D−S\|/N` over archetype **counts** | Kamyab ABM |
| `herding_direction` | `(D−S)/N` over archetype **counts**, −1..+1 | Kamyab ABM |
| `capital_weighted_herding` | the same split weighted by `market_impact` | KZAI addition |

A capital-only definition would make `herding_direction` numerically identical to
`buy_pressure − sell_pressure`, leaving the third field as pure duplication. The two measures
**diverging is the signal**: five small cohorts buying while the whale (35% of capital) sells gives
headcount `+0.67` against capital `−0.20` — the crowd-versus-capital split that a liquidity hunt
feeds on. Both are computed through the same `core.analytics` functions, so there is one
implementation of the formula.

`HOLD` counts toward `N` but toward neither side, so a fully sidelined population scores zero
herding rather than being treated as unanimous.

**Caveat, recorded in the schema:** N = 6 *archetypes*, not 6 traders. This is archetype-level
herding until the M2 numeric engine supplies a real population.

### D2 — `realized_vol_pct` is not the existing `volatility` field

Two numbers that both look like "volatility %", and conflating them would silently corrupt the
market maker's liquidity-hunt arithmetic:

| Field | Meaning |
| :-- | :-- |
| `SimulationContext.volatility` | the **latest bar's** intraday range, `(high−low)/open×100` (`ai/agents/price_agent.py`) |
| `market_stats.realized_vol_pct` | **close-to-close daily σ** over the whole window, `std_return(log_returns(closes))×100` |

Both prompts now name the distinction explicitly, and the `liquidity_hunt_zone` formula is pinned
to `volatility`. A unit test asserts the two never collapse into the same number.

### D3 — Every new numeric field is nullable, defaulting to `None`

Consistent with the WS1 rule (statistics are nullable, never invented) and required so that WS2's
`SimulationResult.model_validate(payload)` still accepts rows written before this change.

### D4 — `ContextMarketStats` carries `n_observations`

Excess kurtosis over ~29 daily returns is noisy. Publishing the sample size next to the metric is
the honest form; `core.analytics` already returns `None` below its guards.

### D5 — `_compute_aggregates` became a `@staticmethod`, and the tests call it

`tests/unit_tests/simulation/test_population_math.py` contained a hand-written **copy** of the
aggregation math in a local `_aggregate()` helper — a duplicate that could keep passing while the
implementation it claimed to describe drifted away from it. It now delegates to the real method.

### D6 — Population summary strings moved into `ai/prompts/simulation/`

`MarketMakerAgent.run` and `GameTheoristAgent.run` each built a near-identical summary line inline:
prompt text living inside an agent, against the project rule, in two copies. Now one module,
`ai/prompts/simulation/population_summary.py`, with a variant per consumer and a single herding
fragment that is **omitted entirely** when the values are `None`.

---

## 4. Files changed

**Schemas**
- `ai/schemas/simulation/simulation_context.py` — new `ContextMarketStats`; `market_stats` field
- `ai/schemas/simulation/population.py` — 3 herding fields + the N=6 caveat
- `ai/schemas/simulation/simulation_result.py` — `ml_prediction`, `ml_confidence`, `latest_price`

**Logic**
- `ai/chains/financial_simulation_chain.py` — `_build_market_stats()`, `_classify_vol_regime()`,
  regime thresholds; `build_simulation_context` now sets `rsi` and `market_stats`
- `ai/agents/simulation/population_simulation_agent.py` — herding in `_compute_aggregates`
- `ai/agents/simulation/simulation_report_agent.py` — echoes the three ML fields
- `ai/agents/simulation/{market_maker,game_theorist}_agent.py` — use the shared summary builder

**Prompts**
- `ai/prompts/simulation/population_summary.py` (new)
- `ai/prompts/simulation/market_maker_prompt.py` — herding + the two-volatility distinction; when
  the measures disagree, the **headcount** side is the huntable one (many small, late positions are
  what stop-clusters are made of)
- `ai/prompts/simulation/game_theory_prompt.py` — herding raises `trap_probability` when it confirms
  the crowded side; disagreement points `dominant_group` at `whales`; near-zero intensity caps
  `trap_probability` low regardless of how confident the other signals sound

Personality prompts were **not** touched — they already document `rsi` and simply start receiving
real values.

### Regime thresholds (provisional)

`low < 1.5% ≤ normal ≤ 4.0% < high` on daily σ. BTC's measured full-history σ is ~2.2%, so these
bracket "normal" around it. Marked provisional in the code: M2 should recalibrate them against
measured data rather than inherit them.

---

## 5. Tests (all zero-LLM)

| File | Covers |
| :-- | :-- |
| `tests/unit_tests/simulation/test_context_enrichment.py` (new, 13) | RSI populated / null below 15 closes / saturates at 100; `market_stats` shape and `n_observations`; σ ≠ intraday range; regime bucketing; flat series → σ 0 with null kurtosis; no-price path; JSON payload shape |
| `tests/unit_tests/simulation/agents/test_population_simulation_agent.py` (extended) | all-BUY → intensity 1.0; all-HOLD → 0.0 not null; **headcount/capital divergence**; capital flipping sign when the whale outweighs the crowd |
| `tests/unit_tests/simulation/agents/test_population_summary.py` (new, 9) | both summaries keep their original fields; herding fragment format; fragment absent when unmeasured |
| `tests/unit_tests/simulation/schemas/test_simulation_result_schema.py` (extended) | ML echo defaults, JSON round-trip, herding defaults `None` |
| `tests/unit_tests/simulation/test_population_math.py` | `_aggregate()` now delegates (D5) |
| `tests/integration_tests/simulation/test_financial_simulation_chain.py` | chain echoes ML fields; herding populated despite fully mocked LLMs (the population agent is zero-LLM) |

Result: **221 passed, 65 skipped** across `tests/unit_tests/`; 160 passed across the simulation +
analytics + integration subset.

---

## 6. Verification

```bash
venv/Scripts/python.exe -m pytest tests/unit_tests/ -q                     # 221 passed, 65 skipped
venv/Scripts/python.exe -m pytest tests/integration_tests/simulation -s    # passed
```

Read-only check against real Binance data (no chain run, so no LLM call):

```
source=binance  closes=144
latest_rsi=55.15
market_stats={'realized_vol_pct': 2.0498, 'excess_kurtosis': 0.5621,
              'n_observations': 143, 'vol_regime': 'normal'}
```

`realized_vol_pct` 2.05% agrees with the `std_return ≈ 0.022` reference measured in
[plan 001](001-stylized-facts-foundation.md), which is the cross-check that the context builder is
reading the same series the `metrics` command does.

**No live simulation run was spent.** The Phase 3A budget is 2 live runs
([ROADMAP §4](../ROADMAP.md#4-llm-cost-policy-hard-rules)); spending one here would print a result
and lose it. Both belong to WS2, once `simulation_runs` exists and a run is persisted and scoreable.

---

## 7. What this unblocks

- **WS2** — `SimulationResult` now carries everything a persisted row needs to stand alone.
- **WS3** — the echoed `ml_prediction` is the XGBoost baseline column the evaluator scores against.
- **WS5** — the herding gauge on the Simulation Dashboard reads `herding_direction` /
  `herding_intensity` directly; the Market Metrics page reads `vol_regime`.
- **M2** — `capital_weighted_herding` is the archetype-level stand-in for the imitation-threshold
  herding term the numeric engine will compute over a real population.

---

*For informational purposes only. Not financial advice.*
