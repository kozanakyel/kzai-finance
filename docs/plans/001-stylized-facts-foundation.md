# Plan 001 — Stylized Facts Foundation (Phase 3A / WS1)

> **Status:** ✅ Shipped · **Date:** 2026-07-19 · **Cost:** $0.00 (zero LLM calls)
> **Roadmap slice:** [ROADMAP §6 WS1](../ROADMAP.md#6-month-1-implementation-detail-phase-3a--app-v01) · **Next:** WS4 (context enrichment + herding)

The first executable step of Phase 3A. It builds the statistical layer everything
else in the program depends on: the M2 engine's realism score, the M3 genetic
calibrator's fitness function, and the RSI that the simulation context has always
referenced but never populated.

---

## 1. Why this comes first

```mermaid
flowchart TB
    WS1["**WS1 — core/analytics**<br/>stylized facts · RSI · herding · distance"]

    WS1 -->|"latest_rsi()"| A["WS4 — SimulationContext.rsi<br/>(field exists, never populated)"]
    WS1 -->|"herding_intensity()"| B["WS4 — PopulationSimulationAgent<br/>herding fields"]
    WS1 -->|"stylized_facts_distance()"| C["M3 — GA fitness function<br/>(reused unchanged)"]
    WS1 -->|"same function"| D["M2 — engine realism score"]
    WS1 -->|"compute_stylized_facts()"| E["M1 — main.py metrics"]

    style WS1 fill:#1f3a5f,color:#fff
```

One module, four consumers. It has no database and no LLM dependency, so it could
ship and be verified in a single pass — the lowest-risk possible start.

---

## 2. Provider audit — can we do this without Binance?

Every stylized fact is computed from the closing-price series alone, so the
question was worth settling with numbers rather than assumption. All four chains
were run against real endpoints over 425 daily BTCUSDT bars:

| Provider | API key | daily σ | excess kurtosis | \|r\| ACF(1) | Hill right | Hill left | `buy_sell_ratio` |
| :-- | :-- | --: | --: | --: | --: | --: | :-- |
| `binance` | **required** | 0.02185 | 6.855 | 0.1957 | 4.254 | 3.176 | 0.512 |
| `yfinance` | no | 0.02194 | 7.049 | 0.1999 | 4.212 | 3.411 | `None` |
| `ccxt_kraken` | no | 0.02184 | 6.874 | 0.1963 | 4.183 | 3.385 | `None` |
| `ccxt_binance` | no | 0.02184 | 6.891 | 0.1956 | 4.254 | 3.176 | `None` |

Scoring each fingerprint against the Binance one with `stylized_facts_distance`:

| Comparison | Distance |
| :-- | --: |
| `ccxt_binance` vs `binance` | 0.00005 |
| `ccxt_kraken` vs `binance` | 0.00058 |
| `yfinance` vs `binance` | 0.00093 |
| **BTC's own last 90 days vs its last 365** | **0.63 – 0.71** |

**Conclusion: the data source is irrelevant to this layer.** Switching providers
moves the fingerprint ~700× less than a genuine change of market regime does. The
key-free chain `PRICE_PROVIDER_ORDER=yfinance,ccxt_kraken` is a first-class way to
run the pipeline.

The one capability genuinely lost without Binance is the taker buy/sell split.
`PriceAgent` substitutes `buy_sell_ratio=1.0` when a provider has no split while
Binance writes ~0.5, so a `daily_prices` table filled from mixed providers carries
an inconsistent feature scale into the XGBoost model. Tracked in
[ROADMAP §10](../ROADMAP.md#10-idea-backlog--extension-points).

### Three bugs found while auditing

| # | Bug | Impact |
| :-- | :-- | :-- |
| 1 | `yfinance_provider` passed `multi_level_column=False`, a kwarg yfinance does not have | Every yfinance call raised `TypeError`. The advertised `binance → yfinance → ccxt` fallback was really `binance → ccxt`. |
| 2 | Its network tests wrapped the call in `except Exception: pytest.skip(...)` | Bug 1 was reported as "yfinance unavailable" and stayed green indefinitely. |
| 3 | `test_financial_simulation_chain.py` imported the non-existent `MarketDirection` | The file failed at import, so the whole simulation integration suite never ran. |

Fixing #3 surfaced a fourth: the chain mocks returned **JSON strings**, but every
`*Service.execute()` in `ai/services/simulation/` is typed `-> Schema` and parses
internally. All six personality agents, the market maker and the game theorist were
silently catching `AttributeError` and returning fallbacks, so the "integration"
tests only ever exercised the failure path.

---

## 3. What gets computed

```mermaid
flowchart LR
    P1["binance"] --> FB
    P2["yfinance"] --> FB
    P3["ccxt_kraken"] --> FB
    FB["FallbackDataProvider<br/>list[OHLCVBar]"] --> CL["closes: list[float]"]
    DB[("DataStore.fetch_prices<br/>--source db")] -.-> CL

    CL --> LR["log_returns<br/>r_t = ln(p_t / p_t−1)"]
    CL --> RSI["rsi_series — Wilder<br/>moved from chart_builder"]

    LR --> M1["mean_return · std_return"]
    LR --> M2["excess_kurtosis<br/>fat tails"]
    LR --> M3["acf(r, 1)<br/>linear unpredictability"]
    LR --> M4["acf(|r|, 1/5/10/20)<br/>volatility clustering"]
    LR --> M5["hill_tail_index<br/>right + left"]

    M1 & M2 & M3 & M4 & M5 --> REP["StylizedFactsReport<br/>every field nullable"]
    RSI --> REP

    REP --> DIST["stylized_facts_distance<br/>= GA fitness = realism score"]
    REP --> CLI["main.py metrics"]

    style REP fill:#1f3a5f,color:#fff
    style DIST fill:#4a2f6f,color:#fff
```

### Formulas and real reference values

With `μ` and `σ` the mean and population standard deviation of the log returns:

| Metric | Formula | Real BTC (365d) | What it tells us |
| :-- | :-- | --: | :-- |
| `std_return` | `σ = sqrt( Σ(rₜ−μ)² / n )` | **0.0219** | daily volatility ≈ 2.2 % |
| `excess_kurtosis` | `Σ(rₜ−μ)⁴ / n / σ⁴ − 3` | **6.9** | fat tails; a normal distribution scores 0 |
| `acf(r, 1)` | `Σₜ₌ₗⁿ (rₜ−μ)(rₜ₋ₗ−μ) / Σ (rₜ−μ)²` | **−0.03** | returns are not linearly predictable |
| `acf(\|r\|, l)` | same, on `\|rₜ\|` | **0.196 / 0.136** (l = 1 / 5) | volatility clustering: positive, slow decay |
| `volatility_clustering_score` | mean of `acf(\|r\|, l)` over l = 1..20 | **0.051** | one scalar summary (M2 exit criterion) |
| `hill_tail_index` | `α̂ = k / Σᵢ₌₀ᵏ⁻¹ ln( x₍ᵢ₎ / x₍ₖ₎ )`, `k = max(5, ⌊0.05·n⌋)` | right **4.25**, left **3.18** | tail thickness; **left < right, so crashes are heavier than pumps** |
| `herding_intensity` | `\|D − S\| / N` | — | how one-sided the crowd is (WS4 feeds this) |
| `herding_direction` | `(D − S) / N ∈ [−1, 1]` | — | which way it leans |

These are the numbers the M2 engine has to reproduce and the M3 GA optimises toward.

### Honesty guards

A short window must never be papered over with a fabricated statistic. Every metric
is nullable and every unavailable one is listed in `StylizedFactsReport.skipped_metrics`:

| Guard | Rule |
| :-- | :-- |
| Moments | `n < 4` → `excess_kurtosis = None` |
| ACF | `lag ≥ n`, or a constant series → `None` |
| Hill | fewer than **50** observations *in that tail* → `None` |
| Hill ties | top-k all equal → `None` (see below) |
| Zero variance | detected **relatively**, not against 0 (see below) |

Two of these came directly out of testing, and both were real defects:

* **Floating-point residue read as signal.** Summing `0.01` a hundred times leaves
  ~7e-18 of error, so a *constant* series had a strictly positive variance. The
  original `denominator > 0` check divided that noise by itself and reported
  `volatility_clustering_score = 0.895` — a textbook clustering signature produced
  entirely by rounding. The test is retained as a regression guard.
* **Tied tails exploding.** A discrete or periodic series can have its k largest
  magnitudes identical, making the log-spread 0 and the Hill estimate ~5e14. That
  is an unmeasurable tail, not an infinitely thin one, so it now returns `None`.

### The fitness function, and why it is normalised

`stylized_facts_distance(model, real)` is the single shared objective:

```
distance = Σᵢ wᵢ · ( (mᵢ_model − mᵢ_real) / sᵢ )²  /  Σᵢ wᵢ
```

The Kamyab GA formula is the unnormalised `Σ wᵢ (Δmᵢ)²`, available via
`normalize=False`. It is not the default, because on real data
`excess_kurtosis ≈ 6.9` while `std_return ≈ 0.022`: a 20 % relative error on
kurtosis produces a raw squared term **~10⁵ times larger** than the same relative
error on volatility, so the optimiser would tune tails and ignore volatility
clustering entirely. Dividing by `sᵢ = max(|mᵢ_real|, floorᵢ)` puts every metric on
a comparable footing; `test_normalization_prevents_kurtosis_from_dominating`
pins both behaviours.

Dividing by the **used** weight matters too: without it, a series too short for
Hill estimates would simply lose two error terms and score as more realistic than
a longer one.

| Metric | Weight | Metric | Weight |
| :-- | --: | :-- | --: |
| `excess_kurtosis` | 0.30 | `acf_abs_10` | 0.05 |
| `std_return` | 0.20 | `hill_right` | 0.075 |
| `acf_abs_1` | 0.20 | `hill_left` | 0.075 |
| `acf_abs_5` | 0.10 | `acf_return_1` | 0.0 (diagnostic) |

`DistanceResult` returns a per-metric contribution breakdown, ranked — this is the
data the M3 GA dashboard will chart.

### Pure stdlib, and when that stops being enough

`core/` permits no dependency beyond pydantic, so this is `math` and plain Python.
At 400 returns × 20 lags it is sub-millisecond. If the M3 GA (50 individuals × 10
replications × N generations) ever becomes fitness-bound, the answer is a numpy
mirror under `ai/engine/` pinned to this module's output by an equality test —
`core` stays pure. Recorded in [ROADMAP §10](../ROADMAP.md#10-idea-backlog--extension-points).

---

## 4. What shipped

| Area | Files |
| :-- | :-- |
| **New module** | `core/analytics/{__init__,indicators,stylized_facts}.py` |
| **RSI consolidation** | Wilder RSI moved out of `infra/reporting/chart_builder.py`; `ChartBuilder._compute_rsi` now delegates, so charts and `SimulationContext.rsi` cannot drift apart |
| **CLI** | `main.py metrics` + `"metrics"` added to the `parse_args` command whitelist |
| **Provider fix** | `infra/services/providers/yfinance_provider.py` (`multi_level_index`) |
| **Tests (all free)** | `tests/unit_tests/analytics/` (7 files, 77 tests), `tests/unit_tests/infra/providers/test_yfinance_contract.py` |
| **Test repairs** | simulation chain mocks now return parsed schemas; `PriceDirection` import; `MagicMock(spec=IChatCompletionModel)` |
| **Docs** | this plan · `core/AGENTS.md` · `infra/services/providers/AGENTS.md` · `docs/README.md` · root `README.md` · `ROADMAP.md` §10 |

### The `metrics` command

```bash
# default chain (Binance first)
venv/Scripts/python.exe main.py metrics --symbol BTCUSDT --window 90 --full-window 365

# no API key anywhere
venv/Scripts/python.exe main.py metrics --symbol BTCUSDT --provider-order yfinance,ccxt_kraken

# from the database, or as JSON for the future Streamlit app
venv/Scripts/python.exe main.py metrics --symbol BTCUSDT --source db --json-out metrics.json
```

It prints the recent window beside full history, the drift distance between them,
the top contributing metrics, and anything skipped for lack of data.

---

## 5. Test strategy — everything free by default

`pytest.ini` already tiers tests as `free` / `db` / `network` / `cost`, with only
`free` running by default. Every test added here is `free`: **no LLM, no database,
no network**.

```mermaid
flowchart TB
    subgraph FREE["free — runs on plain pytest · $0 · offline"]
        T1["test_indicators.py<br/>RSI parity vs ChartBuilder · bounds · short input"]
        T2["test_stylized_facts_moments.py<br/>hand-computed μ/σ/kurtosis · guards"]
        T3["test_stylized_facts_acf.py<br/>alternating series · biased peak (n−lag)/n<br/>float-residue regression"]
        T4["test_hill_tail.py<br/>deterministic Pareto grid · tie regression"]
        T5["test_herding.py<br/>|D−S|/N edge cases"]
        T6["test_distance.py<br/>identity · monotonicity · normalisation · skips"]
        T7["test_report_guards.py<br/>nullability contract · JSON round-trip"]
        T8["test_metrics_command.py<br/>CLI routing · offline handler"]
        T9["test_yfinance_contract.py<br/>kwargs vs inspect.signature"]
    end
    subgraph NET["network — opt-in --run-net · free but needs internet"]
        T10["provider tests<br/>real endpoints"]
    end
    FREE --> CI["default: pytest"]
    NET --> MAN["manual: pytest --run-net"]

    style FREE fill:#14532d,color:#fff
    style NET fill:#3f3f14,color:#fff
```

Three of these are worth calling out as design choices rather than routine coverage:

* **Deterministic Pareto, no RNG.** The Hill test uses exact quantiles
  `xᵢ = (1−uᵢ)^(−1/α)` rather than random draws, so the expected estimate is a fixed
  number and the test can never flake. It also asserts the estimator's known
  small-sample upward bias *shrinks* with n (2.40 at n=100 → 2.16 at n=400 →
  2.08 at n=1000).
* **RSI parity.** `ChartBuilder()._compute_rsi(closes) == rsi_series(closes)` — the
  report charts must not move by a decimal because of the refactor.
* **Signature contract instead of a network call.** `test_yfinance_contract.py`
  monkeypatches `yf.download` and asserts every kwarg the provider passes exists in
  `inspect.signature(yf.download)`. That catches Bug 1 offline, and will catch it
  again when a future yfinance release renames a parameter. The network tests were
  also narrowed: `TypeError`/`AttributeError` now re-raise instead of skipping.

---

## 6. Verification

```bash
venv/Scripts/python.exe -m pytest tests/ -q                                    # free tier: $0, offline
venv/Scripts/python.exe -m pytest tests/unit_tests/infra/providers -q --run-net # free, needs internet
venv/Scripts/python.exe main.py metrics --symbol BTCUSDT
venv/Scripts/python.exe main.py metrics --symbol BTCUSDT --provider-order yfinance,ccxt_kraken
```

| Acceptance criterion | Result |
| :-- | :-- |
| Free tests green, no network/LLM/DB traffic | ✅ 77 new tests; suite green apart from one pre-existing domain question (below) |
| Binance and key-free runs agree | ✅ kurtosis 6.9 vs 7.1, σ 0.0219 vs 0.0219, Hill 4.25/3.18 vs 4.21/3.41 |
| `distance(report, report) == 0` | ✅ exactly 0.0 |
| RSI output unchanged after the move | ✅ parity test |
| LLM spend | ✅ $0.00 |

**Follow-up (resolved):** the one remaining red test,
`test_whale_impact_with_high_confidence`, turned out to expose a real defect in the
market-impact formula rather than a bad assertion — `population_share × capital_share`
double-counted cohort size and suppressed the whale's influence. Resolved in
[plan 002](002-market-impact-formula.md).

---

*For informational purposes only. Not financial advice.*
