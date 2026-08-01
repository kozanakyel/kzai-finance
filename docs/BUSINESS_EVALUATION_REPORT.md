# KZAI Finance — Business & Product Evaluation Report (Post-Plan-010)

> **What this is:** a full business, product, and market evaluation of the KZAI Finance ABM platform
> at the close of the core-logic + demo scope (plans 001–010 shipped), written from three chairs:
> engineer, business manager, and customer. It also evaluates the **monza** marketing website as a
> product-management artifact.
>
> **Prepared:** 2026-07-25 · **Supersedes:** the 2026-07-01 market viability baseline (removed 2026-08-01 — see §11; recoverable from git history)
> (2026-07-01 — kept as the historical baseline; the delta between the two documents is itself
> evidence of execution).
>
> **Verdict at a glance:** the July 1 report said *"gold-grade engine on a silver-grade go-to-market;
> the #1 unlock is a track record."* Twenty-four days later the #1 unlock is **built and running** —
> two automated daily track records are accruing, the numeric engine passed its statistical realism
> gate, and the GA calibrator honestly reported its own first failure. The product is now in its
> **observation window**: the remaining work is *time and audience*, not code.

---

## Table of contents

1. [Executive summary](#1-executive-summary)
2. [What changed since the July 1 report — the delta scorecard](#2-what-changed-since-the-july-1-report)
3. [Deep feature walkthrough — what each part is and how it works](#3-deep-feature-walkthrough)
4. [Current results — an honest reading](#4-current-results--an-honest-reading)
5. [Business-manager evaluation](#5-business-manager-evaluation)
6. [Customer-view evaluation](#6-customer-view-evaluation)
7. [The monza website — product-manager evaluation](#7-the-monza-website--product-manager-evaluation)
8. [Market evaluation — does this live in the market?](#8-market-evaluation--does-this-live-in-the-market)
9. [Future of the project — recommendations](#9-future-of-the-project--recommendations)
10. [Experts and communities for feedback](#10-experts-and-communities-for-feedback)
11. [Decision on the old viability report](#11-decision-on-the-old-viability-report)

---

## 1. Executive summary

KZAI Finance is a working, tested (534 unit tests across 78 test files, 178 Python modules),
three-layer crypto-market intelligence platform whose differentiator is **behavioral agent-based
market simulation with statistical self-validation**:

- A **daily Bloomberg-style report pipeline** (Phase 1) — commodity, but well-built.
- An **LLM behavioral simulation** (Phase 2) — six capital-weighted personality archetypes, a
  market-maker agent, a game-theorist agent, a weighted-vote verdict.
- A **validation layer** (Phase 3A) — stylized-facts statistics, append-only run persistence, a
  track-record evaluator that always shows baselines, a daily cron.
- A **pure-numpy population engine** (M2) — zero LLM cost, seeded, and *statistically validated*
  against real BTC (fat tails + volatility clustering: **MET**, 2026-07-24).
- A **GA calibrator with a walk-forward gate** (M3) — and it just proved its honesty by publishing a
  **NOT MET** verdict on its own first run.
- A **daily $0 numeric forecast** (plan 010) — a second, independent track record accruing alongside
  the LLM one.

**The single most important fact in this report:** the product's core claim — *"we are the
anti-black-box; we publish our track record against honest baselines"* — is no longer a plan. It is
running code with rows in a database. What it lacks is **sample size** (7 scored days vs. the 30-day
credibility floor) and **audience** (no public deploy yet). Both are calendar problems, not
engineering problems. That is exactly where a research-credibility product should be at this stage.

---

## 2. What changed since the July 1 report

The July 1 viability report scored the project before any of plans 001–010 existed. Re-scoring the
same dimensions today:

| Dimension | Jul 1 | Jul 25 | What moved it |
| :-- | :--: | :--: | :-- |
| Engineering quality / architecture | 5 | 5 | Held: layer rules enforced, 534 tests, append-only guarantees tested |
| Novelty of core idea (behavioral sim) | 4 | **4.5** | Numeric engine + GA calibration deepen the ABM claim beyond prompting |
| Proven predictive edge | 1 | **2** | Evaluator + baselines + 7 forward-scored days exist; sample still below the 30-day floor |
| Statistical validity of the simulation | — (not scored) | **4** | Fat tails + volatility clustering reproduced and verified on 4 seed bases; GA walk-forward gate live |
| Data moat | 2 | **2.5** | The predictions-vs-outcomes dataset is now accruing daily and cannot be backfilled honestly — time-gated moat |
| Regulatory readiness | 2 | 2 | Unchanged: disclaimers everywhere, no formal compliance pass |
| Go-to-market clarity | 2 | **3** | VP canvas, KPI gates, monza website exist; still pre-launch, no pricing |
| Defensibility / moat | 2–3 | **3** | Validation methodology + honest-verdict culture is hard to fake; still copyable in principle |

The July 1 report's three "make it gold" moves and their status:

1. **"Lead with the simulation, not the report"** → ✅ done. Home.py leads with the simulation
   verdict; the app's flagship page is the simulation dashboard; the engine is the roadmap's center.
2. **"Build and publish a track record"** → 🟡 built, accruing, not yet *published* (no public
   deploy until M4 — deliberate).
3. **"Pick a wedge niche"** → 🟡 partially. The VP canvas commits to prosumer traders first,
   B2B/API later. The trap-detection/manipulation-early-warning wedge from the July report remains
   the strongest unclaimed positioning (see §8).

---

## 3. Deep feature walkthrough

### 3.0 The system at a glance

```mermaid
flowchart TB
    subgraph P1["Phase 1 — Daily Report Pipeline"]
        PRICE["Price data<br/>Binance → yfinance → CCXT"] --> NEWS["Perplexity news research"]
        NEWS --> SENT["LLM sentiment (5 buckets)"]
        SENT --> XGB["XGBoost 10-feature<br/>next-day direction"]
        XGB --> PDF["Bloomberg-style PDF/MD<br/>5 charts, cited, TR/EN"]
    end

    subgraph P2["Phase 2 — LLM Behavioral Simulation (9 LLM calls ≈ $0.035)"]
        CTX["SimulationContext<br/>price + news + sentiment + RSI + regime stats"]
        CTX --> SCN["Scenario Generator (LLM)"]
        SCN --> PERS["6 Personality Agents (LLM ×6)"]
        PERS --> POP["Population pressure<br/>(pure math, zero LLM)"]
        POP --> MM["Market Maker (LLM)"]
        MM --> GT["Game Theorist (LLM)"]
        GT --> VOTE["Weighted-vote SimulationResult"]
    end

    subgraph M2M3["M2–M3 — Numeric Engine + Calibration ($0)"]
        ENG["Population engine<br/>pure numpy, seeded, zero LLM"]
        GA["GA calibrator<br/>walk-forward gated"]
        MAP["LLM parameter mapper<br/>1 call/day → 4 bounded signals"]
        GA -->|"calibrated θ (only if MET)"| ENG
        MAP -->|"daily tilt"| ENG
        ENG --> FC["64-replication forecast<br/>agreement-fraction verdict"]
    end

    subgraph VAL["Phase 3A — Validation Layer"]
        SF["core/analytics<br/>stylized facts (pure stdlib)"]
        DB[("simulation_runs +<br/>calibration_runs<br/>append-only")]
        EVAL["Track-record evaluator<br/>vs 3 baselines"]
    end

    P1 --> CTX
    VOTE --> DB
    FC --> DB
    DB --> EVAL
    SF -.->|"realism score / GA fitness"| ENG
    SF -.->|"fitness"| GA
    DB --> APP["Streamlit app — 7 pages, $0 to browse"]
    EVAL --> APP
```

Two verdicts land in the database every day, from two independent engines, and the evaluator scores
both against the same three baselines. That dual-track design is the product's scientific core.

### 3.1 Phase 1 — the daily report pipeline

**What it is:** an automated research analyst. **How it works:** OHLCV bars flow through a provider
chain (Binance primary — the only source of the real taker buy/sell ratio; yfinance and CCXT
fallbacks); Perplexity researches the day's news; an LLM classifies sentiment into 5 buckets; a
10-feature XGBoost model predicts next-day direction (UP/DOWN/NEUTRAL at a ±1.0% band); a mini-class
LLM writes the Bloomberg-style narrative with citations; the reporting layer renders MD + navy-theme
PDF with 5 matplotlib charts. Everything caches in Postgres (Supabase) so re-runs are cheap.

**Business read:** commodity capability — dozens of tools do this — but it is the *feedstock* for
everything else: the news/sentiment features feed both the LLM simulation context and the daily
engine-parameter mapper. Its XGBoost output doubles as an honest baseline the simulation must beat.

### 3.2 Phase 2 — the LLM behavioral simulation chain

**What it is:** the original novel IP — "who is in the market, what capital do they control, what
will they do next?" **How it works, step by step:**

1. `build_simulation_context` assembles the day's prices, news, sentiment, RSI, realized volatility,
   kurtosis, and volatility regime into one `SimulationContext`. Statistics are **nullable, never
   invented** — a short window yields `None`, not `0.0`.
2. A **Scenario Generator** (1 LLM call) writes plausible bull/bear/sideways scenarios with
   probabilities.
3. **Six personality agents** (6 parallel LLM calls) each reason *in character*. The archetypes are
   grounded in the behavioral-finance literature (biases named with academic references in the
   prompts — Prospect Theory 1981, Asch 1951):

| Archetype | Population | Capital | Encodes |
| :-- | :--: | :--: | :-- |
| FOMO Trader | 25% | 10% | Herd mentality, recency bias, buys tops |
| Methodical Investor | 20% | 30% | Disciplined, bias-resistant, slow |
| Whale Accumulator | 3% | 35% | Technical, patient, moves markets |
| Cautious Investor | 30% | 15% | Loss-averse, waits for confirmation |
| Speculator | 15% | 7% | High-risk momentum chaser |
| Panic Seller | 7% | 3% | Capitulates on drawdowns |

4. The **Population agent** (zero LLM — pure math) aggregates decisions into buy/sell/hold pressure
   two ways at once: by **headcount** and by **capital weight**. Measuring both is deliberate — when
   the crowd leans one way (+0.67 headcount herding) while capital leans the other (−0.20), that
   divergence is exactly the setup a liquidity hunt feeds on.
5. The **Market Maker agent** (1 LLM call) reads the pressure map and names the crowded side, the
   liquidity-hunt zone, and its preferred strategy.
6. The **Game Theorist agent** (1 LLM call) names the trap type (bull/bear trap) and its
   probability, with a payoff summary.
7. The **Report agent** (zero LLM) produces the final weighted-vote verdict with confidence, an
   **invalidation condition**, and a risk warning — echoing the XGBoost prediction so every stored
   row is self-describing and comparable.

**Cost:** 9 mini-class LLM calls ≈ $0.035/run. **Business read:** this is the explainability
product. No competitor's output says *"the crowd is long, capital is flat, the market-maker
incentive is a downside liquidity hunt, bull-trap probability 0.6, invalidated above X."*

### 3.3 Phase 3A — the validation layer (the trust machine)

Four components turn claims into evidence:

- **`core/analytics` stylized facts** (pure stdlib + pydantic): log returns, excess kurtosis,
  autocorrelation of absolute returns (volatility clustering), Hill tail indices (left = crash tail,
  right = pump tail), herding intensity/direction — and one distance function,
  `stylized_facts_distance`, that doubles as the M2 realism score and the M3 GA fitness. One
  yardstick everywhere.
- **Append-only `simulation_runs`** — every run gets a UUID; nothing is ever overwritten. A test
  asserts the index is non-unique so a future refactor toward "one row per day" *fails loudly*.
  You cannot quietly rewrite history; that is the whole point.
- **The track-record evaluator** — hit rate and calibration curves segmented by `engine_version`,
  always scored against three baselines **on the identical day set**: XGBoost, always-UP, and
  persistence. It refuses to flatter: below 30 evaluated days it prints "this is a plumbing check,
  not a track record."
- **The daily cron** (`scripts/daily_run.py`) — forward-only by design. Backfilling was explicitly
  rejected because researching a past date's news *today* returns articles written after the fact —
  hindsight leaking into the one number the product exists to keep honest.

### 3.4 M2 — the numeric population engine

**What it is:** the LLM simulation re-founded as a real ABM — thousands of runs, zero LLM cost,
fully reproducible. **How it works:** each archetype's population moves through behavioral states
(watching → accumulating → FOMO-buying → holding → exiting → panic-selling) via regime-gated Markov
transitions; capital follows a Pareto distribution (whales exist by construction); price updates by
excess demand with **asymmetric up/down impact** (crashes are sharper than rallies — as in the data);
herding is an imitation threshold; per-archetype memory windows drive trend expectations; every run
is seeded.

**The validation:** the engine's exit criterion was never "looks right" — it was *reproduce the two
statistical signatures every real market has*: fat tails (excess kurtosis > 0) and volatility
clustering (positive abs-return ACF at lags 1–20). **MET on 2026-07-24**, verified on four
independent seed bases, distance to real BTC improved 1.53 → 1.01. This is the "realism score no
competitor shows" from the value proposition — and it is real.

**The LLM's only role** (plan 007): one call per day maps news/sentiment into **four bounded
signals** that deterministically tilt engine parameters. The LLM never makes per-step decisions —
it is a translator, not a trader. A `--signals` bypass makes the whole path $0.

### 3.5 M3 — GA calibration with a walk-forward gate

**What it is:** automated parameter search. The engine has ~29 genes (population/capital shares,
memory windows, impact coefficients, herding threshold, imitation strength, noise…). Hand-tuning
cannot find the set whose *generated* market statistically matches the *real* one; a genetic
algorithm searches for it. **How it works:** tournament selection (k=2), crossover 0.7, mutation
0.05, elitism 2, warm start from the current default; fitness = `stylized_facts_distance` over fixed
seeds (common random numbers — so fitness differences come from genes, not luck); and the crucial
part: a **walk-forward gate** — the winning θ must also beat the default on the most recent 150
closes it never saw, with fresh seeds. Only a MET verdict lets a θ into production; the verdict is
published either way.

### 3.6 Plan 010 — the daily $0 numeric verdict

Each day the engine pulls the **latest MET** calibrated θ from the database (falling back to the
validated default while none exists), tilts it with the mapper's four signals, runs **64 seeded
replications**, and derives the forecast as an **agreement fraction**: `p_up` is literally the share
of replications whose cumulative return cleared +1.0%. Confidence is the winning share *with its
denominator carried alongside* — never an invented probability. Ties resolve to NEUTRAL because "the
replications cannot agree" honestly means "no direction". This lands in `simulation_runs` as
`engine-numeric-v1` — the second track record.

### 3.7 The Streamlit app — seven pages, $0 to browse

| Page | What the user sees | Cost |
| :-- | :-- | :--: |
| Home | Latest LLM verdict card + numeric-engine secondary line | $0 |
| 1 · Simulation Dashboard | Donut of pressures, 6 personality cards with reasoning, herding gauge, MM panel (liquidity-hunt zone), GT panel (trap probability), scenario bars | $0 |
| 2 · Track Record | Cumulative hit-rate, calibration chart, baseline comparison bars, per-day ✓/✗ markers on candles | $0 |
| 3 · Market Metrics | Stylized-facts table, realism distance, RSI + vol regime | $0 |
| 4 · Run Simulation | The **only** page that can spend money — today only, cost estimate, confirm gate | ~$0.035 |
| 5 · Population Engine | Playground: signal/θ sliders → live engine runs, price-path spaghetti, state evolution, realism score | $0 (one optional $0.005 mapper click) |
| 6 · GA Calibration | Run selector, MET/NOT-MET badge, convergence chart, gene-delta table, copyable θ | $0 |

The **cost policy is a product feature**: browsing is free, tests never call LLMs, one symbol's full
daily operation is ~$0.04 — total burn ~$1.2/month against a $5 KPI ceiling.

---

## 4. Current results — an honest reading

### 4.1 The LLM chain track record (engine `phase3a-ws4`, as of 2026-07-25)

| Metric | Value | Read |
| :-- | :-- | :-- |
| Evaluated days | **7** (floor: 30) | Below credibility floor — a plumbing check, per the evaluator's own caveat |
| Hit rate | **42.9%** | Beats all three baselines on the same days |
| XGBoost baseline | 14.3% | The ML model is currently *worse than random* on this tiny window |
| Always-UP | 28.6% · Persistence: 28.6% | Both beaten |
| Directional hit rate | 33.3% (3 days) | Too small to mean anything |
| Calibration | 4 low-conf days → 50% observed; the one 85%-confidence call hit | Early shape is not embarrassing |

**Honest read:** encouraging *direction*, meaningless *sample*. The correct response is exactly what
the roadmap says: wait. ~30 days land in late August; the M4 gate wants ≥60.

### 4.2 The numeric engine track record (`engine-numeric-v1`)

First row persisted 2026-07-25; first scoreable day 2026-07-26. Nothing to claim yet — the second
track record has just switched on.

### 4.3 The first GA calibration run — a NOT MET, and why that is good news

The first full run (550-close window, 150-close holdout, 50×60 GA, ~48 minutes) produced:

| Window | Calibrated θ | Default θ | Winner |
| :-- | :--: | :--: | :-- |
| In-sample fitness (lower = better) | **0.458** | 1.314 | Calibrated, by ~3× |
| Out-of-sample fitness | 75.9 | **37.9** | **Default** |

**Verdict: NOT MET** — published in `result.json` and on the GA page. This is textbook overfitting,
and the walk-forward gate caught it exactly as designed. Two red flags corroborate:

- **Implausible genes:** the calibrated θ gave whales **25.6% of the population** (default 3%) and
  panic sellers 26.7% — statistically convenient, narratively absurd. This is the roadmap's
  observation-window watch item (3): gene bounds need to be data-defensible (the on-chain
  wealth-distribution backlog row).
- **Identifiability:** `imitation_strength` has ranged 0.007↔0.76 across seeds — some genes are
  simply not learnable from this fitness. The right output is *reporting that*, not tuning harder.
  This is itself a publishable research finding (see §10).

**Business framing:** a system that publishes its own failed calibration is doing the one thing no
competitor does. This NOT MET is a trust asset. Put it in the M4 write-up.

---

## 5. Business-manager evaluation

### 5.1 What the business actually owns today

1. **A validated simulation methodology** — the only retail-facing crypto tool (to our knowledge)
   whose market simulator passes stylized-facts validation and says so with numbers.
2. **A time-gated data moat forming daily** — the forward-only predictions-vs-outcomes log cannot be
   bought or backfilled honestly, by anyone, including competitors. Every day of cron uptime widens
   it. (Corollary: **a missed cron day is an unrecoverable business loss** — watch item #1 for a
   reason.)
3. **A near-zero cost structure** — ~$1.2/month one-symbol burn; the marginal cost of a browsing
   user is $0. The gate-based roadmap means no spend precedes demand proof.
4. **An honesty culture encoded in code** — append-only tables, nullable statistics, baseline-locked
   accuracy reporting, published NOT METs. This is the brand.

### 5.2 SWOT

```mermaid
quadrantChart
    title SWOT — position of each factor
    x-axis Internal --> External
    y-axis Threat --> Advantage
    quadrant-1 Opportunities
    quadrant-2 Strengths
    quadrant-3 Weaknesses
    quadrant-4 Threats
    "Validated ABM engine": [0.2, 0.9]
    "Honest track-record machinery": [0.15, 0.82]
    "Dual-engine design (LLM + numeric)": [0.25, 0.75]
    "~$0 unit economics": [0.3, 0.68]
    "7-day sample, no public proof yet": [0.2, 0.3]
    "Solo dev, single symbol": [0.3, 0.22]
    "No pricing/ICP validation": [0.25, 0.15]
    "Trap-detection wedge unclaimed": [0.75, 0.85]
    "Research write-up as free marketing": [0.8, 0.75]
    "B2B API for exchanges/newsletters": [0.7, 0.65]
    "Incumbents copy the framing": [0.75, 0.3]
    "Regulatory drift into advice": [0.8, 0.2]
    "Track record could turn out mediocre": [0.7, 0.12]
```

### 5.3 The risk the roadmap does not price fully

**What if 60 days land and the hit rate is ~coin-flip?** The mitigation is already latent in the
positioning but should be made explicit now: **the product's claim is honesty and explanation, not
alpha.** A calibrated 50% hit rate *with published calibration curves* still beats every black-box
competitor's unverifiable "80%". The M4 write-up should be drafted to be publishable under *any*
outcome — "here is our measured record, here is the methodology, here is why you can trust the
number" — because the methodology is the moat; the number is just this quarter's weather. If the
write-up only works when the number is good, the business is fragile to its own honesty.

### 5.4 Unit economics sketch (post-gate)

| Lever | Today | At M5 (if gate passes) |
| :-- | :-- | :-- |
| Cost per symbol-day | ~$0.04 | ~$0.04 (engine scales at $0) |
| Cost of 100 browsing users | $0 | ~$10–20/mo VPS (FastAPI) |
| Plausible price points | — | Premium report $10–29/mo retail; API per-call B2B; white-label report for newsletters/exchanges |
| Break-even | — | ~2–3 retail subscribers cover all infra + LLM burn |

The cost floor is so low that the *only* scarce resources are the developer's hours and the
calendar. This is the correct shape for a solo-dev research product.

---

## 6. Customer-view evaluation

Walking through the product as the target customer — a serious retail/prosumer crypto trader:

**First session (the "wow" path):** Home shows a verdict card with confidence — good. The
Simulation Dashboard is the genuine differentiator: six personalities *with readable reasoning*, a
herding gauge, a market-maker panel that names the liquidity-hunt zone, a trap probability. No tool
I use (TradingView, Santiment, Glassnode) tells me *"the crowd is long but capital is not, and
here is who profits from that."* The playground page ("build your own market") is the shareable
artifact — I can test my own assumptions for free.

**Second session (the trust test):** I click Track Record. Today I see 7 days and a caveat banner
saying it is below the 30-day floor. **This is the right long-term move and a weak short-term
first impression** — the honest caveat is the brand, but a 7-day page reads as "new and unproven."
Verdict: correct to delay public launch until ≥30–60 days exist. Do not soften the caveat; grow the
denominator.

**What I would miss as a customer (gaps, ranked):**

1. **"What changed since yesterday?"** — each day's verdict stands alone. A one-line delta
   ("herding flipped from +0.4 to −0.2; MM crowded side moved from longs to shorts") would be the
   single highest-value addition for a daily-return user. *(Small build: the rows are all in the DB.)*
2. **Alerting** — no way to be told when trap probability spikes. Even a daily email/Telegram digest
   of the verdict would create the retention habit. *(Defer to post-gate, but design the premium tier
   around it.)*
3. **One symbol** — BTC only today. ETH is a ~$0.04/day lever already identified in the roadmap.
4. **Jargon on-ramp** — "excess kurtosis," "abs-return ACF," "walk-forward" are trust signals for a
   quant reader but noise for the median prosumer. Each stat needs a hover/expander with a
   plain-language line ("fat tails = extreme days happen more often than a normal distribution
   predicts — real markets have them; our simulator does too").
5. **Mobile** — Streamlit is desktop-first; fine pre-gate, real at M5.

**Customer verdict:** the dashboard already delivers a "this is different" moment. The retention
loop (delta + alerts) and the sample size are what stand between demo and habit.

---

## 7. The monza website — product-manager evaluation

**What it is:** a four-page marketing/product-explanation site (Overview · Technology · Science ·
Roadmap) — React 19 + Vite + Tailwind 4, Netlify-deployed SPA, dark navy theme matching the app and
PDF brand. All copy lives in typed `src/data/*.ts` files with a stated single-source-of-truth
discipline ("so the numbers cannot drift between sections").

### 7.1 What the site gets right (and most startup sites get wrong)

- **The thesis is one sentence and it is the right sentence:** *"We don't predict the market. We
  simulate the people in it."* That is a category-creating claim, not a feature list. The hero
  ("AI agents that think like market participants") and the OG description carry it consistently.
- **The problem section mirrors the VP canvas exactly** — black-box signals, being exit liquidity,
  direction without reasoning — each pain paired with its specific product answer. The
  discovered-pain → designed-reliever mapping survived the trip from strategy doc to marketing copy,
  which almost never happens.
- **Radical honesty as positioning, executed:** the site publishes the *tiny* track record (with
  the 30-day credibility floor stated), explains all three baselines in plain language — including
  *"If the simulation cannot beat our own simpler model, we say so"* — and the footer explicitly
  disclaims signals, advice, and guaranteed returns. The scoring-rules list is the evaluator's
  three policies, verbatim, as marketing. This is the brand, done right.
- **Plain-language metric explainers** — every number on the verdict card (pressure, headcount vs
  capital herding, confidence) gets a "what it means" + "why you care" pair, with sample values that
  deliberately match the hero diagram. Notably: **the website already solves the jargon gap flagged
  for the app in §6 (gap #4)** — port these explainers into the Streamlit pages as expanders.
- **Diagrams as components** (pressure hub with line-thickness = capital share, pipeline flow,
  calibration loop) — the capital-weighting concept is *shown*, not asserted.
- **Discipline encoded in comments:** `science.ts` literally instructs *"Do not mark anything here
  'shipped' until the corresponding juve milestone actually lands."*

### 7.2 Gaps and staleness (ranked, with fixes)

1. **The site is stale in the wrong direction — it under-claims.** `roadmap.ts` still shows M2 as
   "next / in progress" and M3 as "gated"; `science.ts` badges the engine "M2 · in progress"; the
   GA copy says "~15 parameters" (it is 29 genes). Meanwhile the actual news is the best marketing
   the project has: **the engine passed its statistical realism gate on 2026-07-24, and the GA +
   walk-forward machinery shipped and honestly rejected its own first calibration.** The site's
   biggest claim ("success is defined statistically") has *come true* and the site doesn't say so.
   → Update `roadmap.ts` (M2 → shipped with the MET date; M3 → shipped, with the NOT MET story told
   proudly), `science.ts` (status + 29 genes), `trackRecord.ts` (10 runs / 7 evaluated days / 42.9%
   vs 14.3% / 28.6% / 28.6% as of 2026-07-25).
2. **Hand-maintained numbers will keep drifting.** The `trackRecord.ts` comment says "update by
   hand as the run log grows" — with a daily cron, that guarantees permanent staleness. → Cheap fix
   now: a small script in juve that emits `trackRecord.json` from the evaluator (`--json-out`
   already exists) to copy over. Real fix at M4: the site reads a tiny published JSON endpoint, so
   the public number *is* the database number.
3. **No email capture.** The only CTA is `mailto:` — high friction, no audience accumulation. The
   roadmap's own monetization experiments list a waitlist form as step one. → Add a Netlify form
   ("Get the launch write-up") — zero backend, and M4 launch day then has a list to announce to.
4. **No `og:image`.** `twitter:card` is `summary_large_image` but no image is set — shares render
   bare. The pressure-hub diagram is the obvious card.
5. **No link to the product.** Correct today (the app isn't deployed), but the site should be the
   first place the M4 deploy link lands.

### 7.3 PM verdict on the site

As a pre-launch positioning artifact, this is **excellent** — differentiated one-line thesis,
pains mirrored from the canvas, honesty operationalized rather than claimed, and plain-language
science. Its weaknesses are operational, not strategic: stale hand-edited numbers, no audience
capture, and it hasn't caught up to the product's own good news. All fixable in an afternoon; the
data-drift fix (generate, don't hand-edit) is the only structural one.

---

## 8. Market evaluation — does this live in the market?

### 8.1 The competitive field

| Category | Players | What they sell | What they lack vs KZAI |
| :-- | :-- | :-- | :-- |
| Charting/social | TradingView | Charts + community scripts | No behavioral simulation, no validated engine |
| On-chain analytics | Glassnode, Nansen, Santiment | Wallet/flow dashboards | Data, not *interpretation of participants' behavior*; no track record of calls |
| AI narrative/sentiment | Kaito, LunarCrush | Attention/sentiment indices | Sentiment ≠ positioning; black-box scoring |
| Signal sellers / "AI bots" | countless | Unverifiable accuracy claims | The exact anti-pattern KZAI is built against |
| Research letters | Messari, Delphi | Human research | Expensive, not daily-systematic, no calibration curve |

**KZAI's cell is empty in the market:** *statistically validated behavioral simulation with a
public, baseline-anchored track record, at retail price.* Nobody credible occupies it — partly
because it is hard, and mostly because publishing honest accuracy is commercially terrifying for
incumbents whose revenue depends on implied infallibility.

### 8.2 Viability judgment

**Yes, this lives in the market — as a niche credibility product first, not a mass-market app.**
The realistic sequence:

```mermaid
flowchart LR
    A["Research credibility<br/>write-up + public track record<br/>(M4)"] --> B["Audience of quant-curious<br/>prosumers + crypto-Twitter/X<br/>research readers"]
    B --> C["Retail premium tier<br/>(daily verdict + alerts + delta)"]
    B --> D["B2B wedge: trap-detection /<br/>market-mood API for exchanges,<br/>newsletters, trading apps"]
    D --> E["White-label reports<br/>(the Phase-1 pipeline finally<br/>monetizes as a commodity)"]
```

- **The retail path** is real but slow: it monetizes trust, and trust needs the 60-day record plus
  distribution (the write-up, X/Twitter threads showing the daily verdict with receipts).
- **The B2B path** remains what the July 1 report said: the higher-willingness-to-pay wedge.
  An exchange or a big newsletter embedding a "market mood + trap risk" widget pays for
  *differentiation*, not accuracy promises — a much easier sale, and regulation-lighter.
- **The kill criterion** is already encoded in the M4 gate — this discipline is rare and should be
  kept: no server, no mobile app, no spend until >20 engaged users or payment interest.

### 8.3 Regulatory note (unchanged from July 1, still true)

Verdicts + confidence + price zones read adjacent to investment advice. The "not financial advice"
footers are necessary but not sufficient for a *paid* retail tier. Before charging retail money:
a one-time legal review (MiFID II perimeter if EU-facing, plus local rules), and keep the paid
artifact framed as *research/simulation*, never *signals*. The B2B/API route largely sidesteps this.

---

## 9. Future of the project — recommendations

### 9.1 Do now (observation window — cheap, high leverage)

1. **Protect the cron like revenue.** A missed day is unrecoverable. Add a dead-man's-switch alert
   (any free uptime pinger hitting a "did today's row land?" check) rather than relying on memory.
2. **Add ETHUSDT to the daily cron** (~$0.04/day): doubles the track-record accrual rate and turns
   the M4 write-up from "one asset" into "cross-asset."
3. **Run the GA identifiability study** (3–5 seeds, compare θ scatter) — it is watch item (2), it is
   nearly free compute, and it *is* the research write-up's most novel section: "which behavioral
   parameters of a crypto ABM are identifiable from stylized facts alone?"
4. **Draft the M4 write-up now**, outcome-agnostic (§5.3). The NOT MET calibration run is a
   headline exhibit, not a embarrassment.
5. **Tighten GA gene bounds with on-chain data** (the backlog row): BTC wealth-concentration data
   makes whale population/capital bounds defensible and kills the 25.6%-whales failure mode.

### 9.2 Do at M4 (launch)

6. **Public deploy + write-up + daily receipts thread.** The distribution plan is as important as
   the deploy: a daily post of the verdict *before* the outcome, scored publicly the next day, is
   the marketing format this product was born for — it is the track record, performed live.
7. **Add the "what changed since yesterday" delta line** (§6 gap #1) before showing the app to
   strangers.
8. **Plain-language expanders on every statistic** (§6 gap #4).

### 9.3 Decide at the gate (M5+)

9. Retail premium (alerts + digest) **vs** B2B trap-detection API — choose from actual M4 feedback,
   per the existing gate. Design the premium tier around *notification*, not *content* (the content
   is already free; the habit is the product).
10. Only then: FastAPI server, auth, Stripe, mobile.

---

## 10. Experts and communities for feedback

People whose work this project already stands on, and where a solo builder can realistically get
expert eyes:

### Agent-based computational finance (the engine's home field)

| Who | Why relevant | Realistic access |
| :-- | :-- | :-- |
| **Blake LeBaron** (Brandeis) | The canonical agent-based financial-market researcher (Santa Fe artificial stock market lineage); wrote the playbook on validating ABMs against stylized facts | Papers; email with a concrete write-up attached |
| **J. Doyne Farmer** (Oxford INET / Santa Fe) | Complexity economics, market ecology, *Making Sense of Chaos* (2024); his "market ecology" framing matches KZAI's archetype populations | His group publishes actively; INET Oxford seminars are public |
| **Cars Hommes** (U. Amsterdam CeNDEF / Bank of Canada) | Heterogeneous agent models + *learning-to-forecast* lab experiments — the academic twin of the personality agents | CeNDEF working papers; conferences below |
| **Thomas Lux** (Kiel) | The Lux–Marchesi model is the closest published ancestor of your engine (herding + regime switching reproducing fat tails and clustering); also wrote on *estimating* ABMs — directly relevant to the GA identifiability question | Papers first — cite him in the write-up |
| **Robert Axtell** (George Mason) | Large-scale ABM methodology (already in your research notes) | Same |

### Stylized facts & market microstructure (the validation yardstick)

| Who | Why relevant |
| :-- | :-- |
| **Rama Cont** (Oxford) | *The* reference for stylized facts of asset returns (2001) — your `core/analytics` implements his checklist; his papers on herding and volatility clustering are the standard you will be reviewed against |
| **Jean-Philippe Bouchaud** (CFM / École Polytechnique) | Market impact and order-flow — the empirical grounding for your asymmetric `a_up`/`a_down` price-impact terms; *Trades, Quotes and Prices* is the book to check the engine's impact assumptions against |

### Behavioral finance (the archetypes)

| Who | Why relevant |
| :-- | :-- |
| **Terrance Odean** (Berkeley) | Empirical retail-trader behavior (overtrading, disposition effect) — data-grounded checks for the FOMO/panic archetype parameters |
| **Hersh Shefrin** (Santa Clara) | Behavioral finance canon; useful for making the archetype taxonomy citable |

### Where to actually get feedback (ranked by effort-to-signal)

1. **arXiv `q-fin.TR` / `q-fin.CP` preprint** of the M4 write-up — the identifiability study + the
   honest NOT MET calibration is a legitimately novel practitioner paper; posting it is free and is
   how the people above will actually encounter the work.
2. **WEHIA** (Workshop on Economic Science with Heterogeneous Interacting Agents) and the **ESSA**
   social-simulation conference — the exact community for this engine; poster-friendly for
   independents.
3. **Santa Fe Institute** community events / complexity-economics workshops.
4. **r/algotrading and quant Twitter/X** — brutal, fast, free; the daily-receipts thread format
   (§9.2) doubles as the feedback channel.
5. **Crypto research desks** (Kaiko, Amberdata, Coin Metrics research teams) — the plausible first
   B2B design partners; they publish methodology-heavy research and understand calibration language.

---

## 11. Decision on the old viability report

Options considered for `MARKET_VIABILITY_REPORT.md` (2026-07-01):

- **Delete** — rejected at the time (append-only philosophy).
- **Edit in place** — rejected. Rewriting a dated assessment blurs what was known when — the same
  reason `simulation_runs` forbids overwrites.
- **Supersede (chosen 2026-07-25)** — the old report kept its date and content with a banner
  pointing here.

**Reversal (2026-08-01, owner's decision):** the file was removed from the docs tree to reduce
doc clutter during the observation window. The full text remains recoverable in git history
(any commit at or before `5b66a50`); the §2 delta table in this report preserves its key claims.
This paragraph exists so the removal is a recorded decision, not a silent disappearance.

---

*For informational purposes only. Not financial advice.*
