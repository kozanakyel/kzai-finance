# KZAI — Architecture (post-reset, 2026-08-15)

> **We don't predict the market. We simulate the people in it.**
> Core = the behavioral simulation. Nothing else.

This is the single living architecture document. Everything the project used to be
(XGBoost prediction, numeric population engine, GA calibration, engine versioning,
baseline scoring) was measured against reality and removed — the measurement is
preserved in [notes/2026-08-14-reality-audit.md](notes/2026-08-14-reality-audit.md).
What remains is the part that produces something no indicator can: **six behavioral
minds reading the same day differently, an adversarial market-maker/game-theory
read on who gets trapped, and an honest daily log compared against what the market
then actually did.**

---

## 1. What we are now

| Question | Answer |
| :--- | :--- |
| What is this? | A daily behavioral market simulation for BTC: six investor archetypes + market maker + game theorist reason over the same curated newspaper and market context. |
| What does it output? | A structured `SimulationResult`: short/medium bias, confidence, buy/sell/hold pressure, capital-weighted herding, trap probability, liquidity-hunt zone, scenarios, and an invalidation condition — persisted append-only, one row per day. |
| What is it compared against? | Realized closes, directly. Simulation said X, market did Y — that is the whole scoring model. |
| What is it NOT? | Not a signal service, not a predictor, not financial advice. No accuracy claims. |
| What does it cost? | ~$0.12/day per symbol (newspaper ~$0.08 + 9-call simulation ~$0.035). Browsing is $0. |

---

## 2. System overview — one picture

```mermaid
flowchart TB
    subgraph INPUTS["Daily inputs (cache-first, per-day upserts)"]
        P["prices\nyfinance → binance → ccxt"]
        NP["daily newspaper\n6-source search + distill"]
        S["sentiments\n5 scores, scored FROM the digest"]
    end

    subgraph CONTEXT["SimulationContext (typed, nullable-honest)"]
        CTX["price + RSI + market stats\n5 sentiment scores (from the digest)\nnewspaper digest (per-archetype slices)\nwarnings"]
    end

    subgraph SIM["Simulation chain — 9 LLM calls"]
        SC["Scenario Oracle (1)"]
        PA["6 personality agents (6, parallel)\neach reads only ITS newspaper sections"]
        POP["Population aggregation (0 LLM)\nmarket_impact = capital_share × confidence\nherding: headcount + capital-weighted"]
        MM["Market Maker (1)\ncrowded side · liquidity hunt zone"]
        GT["Game Theorist (1)\ntrap type · trap probability"]
        REP["Report agent (0 LLM)\nweighted vote → SimulationResult"]
    end

    DB[("simulation_runs\nappend-only · UUID PK")]
    EVAL["evaluate / weekly-report\nverdicts vs realized closes"]
    OUT["Streamlit app · customer PDF · weekly review"]

    NP --> S
    INPUTS --> CTX --> SC --> PA --> POP --> MM --> GT --> REP --> DB
    DB --> EVAL --> OUT
    P -. "realized closes" .-> EVAL
```

---

## 3. The newspaper pipeline (plan 014 — the input layer's centerpiece)

```mermaid
flowchart LR
    QG["Query generator\n1 LLM call → 6 themed queries"]
    subgraph SEARCH["6 parallel searches — 1:1 tool routing"]
        T1["macro_economic → Tavily"]
        T2["regulatory_political → Groq Compound"]
        T3["market_analysis → OpenAI Web"]
        T4["geopolitical_global → Perplexity Sonar"]
        T5["technical_trading → xAI Web"]
        T6["social_pulse → xAI X Search"]
    end
    D["Distillation\n1 LLM call → 6 nullable themed sections"]
    T[("daily_newspapers\nper-day upsert\nqueries = audit trail\ndigest = distilled sections")]

    QG --> SEARCH --> D --> T
```

Rules that keep it honest: **forward-only** (a paper is only created for today — a
backdated search is hindsight), **cache-first** (the retry cron reads the stored
paper instead of paying twice), **enrichment never dependency** (a missing paper
sets `newspaper_digest: null` + a context warning; the simulation still runs),
**self-healing** (failed distillation re-distills from the stored raw payload at $0).

### Differential information exposure — who reads what

| Archetype | Reads |
| :--- | :--- |
| FOMO Trader | social_pulse · market_analysis |
| Methodical Investor | macro_economic · technical_trading · market_analysis |
| Whale / Accumulator | macro_economic · regulatory_political |
| Cautious Investor | regulatory_political · macro_economic · geopolitical_global |
| Speculator | technical_trading · market_analysis |
| Panic Seller | social_pulse · regulatory_political · geopolitical_global |

The slice is mechanical, not narrated: the personality agent removes the full
digest from its context and substitutes only its own non-null sections. The
scenario oracle, market maker, and game theorist see the whole paper.

---

## 4. The simulation chain — sequence

```mermaid
sequenceDiagram
    participant CTX as SimulationContext
    participant SC as Scenario Oracle
    participant P6 as 6 Personalities (parallel)
    participant POP as Population math (0 LLM)
    participant MM as Market Maker
    participant GT as Game Theorist
    participant REP as Report agent (0 LLM)
    participant DB as simulation_runs

    CTX->>SC: full context
    SC-->>P6: 3-5 scenarios (BULL/BASE/BEAR + invalidation)
    par each archetype
        CTX->>P6: context + its newspaper slice + its profile
        P6-->>POP: action, confidence, capital_flow, reasoning
    end
    POP->>POP: market_impact = capital_share × confidence
    POP->>POP: herding ×2 (headcount, capital-weighted)
    POP->>MM: MarketPressureResult
    MM-->>GT: crowded side, liquidity hunt zone, utility
    GT-->>REP: trap type + probability, payoffs
    REP->>REP: weighted vote (pressure .40 / GT .35 / MM .25)
    REP->>DB: SimulationResult (append-only, never rewritten)
```

Two invariants carry the whole design:

1. **LLMs judge, math aggregates.** The two arithmetic layers (population
   aggregation, final vote) make zero LLM calls — a verdict is reproducible from
   its stored inputs.
2. **Statistics are nullable, never invented.** A missing measurement is `null`
   plus a disclosed warning — never a fabricated neutral.

---

## 5. Target database — clean schema

```mermaid
erDiagram
    prices {
        string symbol PK
        date date PK
        float open
        float high
        float low
        float close
        float volume
        float price_change_pct
        float volatility
    }
    sentiments {
        string symbol PK
        date date PK
        float politics_sentiment
        float fed_sentiment
        float trader_sentiment
        float bitcoin_sentiment
        float overall_sentiment
        text raw_news
        text explanation
    }
    daily_newspapers {
        string symbol PK
        date date PK
        datetime generated_at
        jsonb digest
        jsonb queries
        jsonb payload
        jsonb warnings
        int sources_ok
        int sources_total
    }
    simulation_runs {
        uuid run_id PK
        string symbol
        date simulation_date
        datetime generated_at
        string final_short_term_bias
        string final_medium_term_bias
        float final_confidence
        float total_buy_pressure
        float total_sell_pressure
        float total_hold_percentage
        float weighted_capital_flow
        string dominant_emotion
        string net_market_bias
        float herding_intensity
        float herding_direction
        float capital_weighted_herding
        float latest_price
        jsonb payload
    }
    prices ||--o{ simulation_runs : "realized closes score verdicts"
    daily_newspapers ||--o{ sentiments : "digest scored into"
    daily_newspapers ||--o{ simulation_runs : "context input"
```

**Removed in the 2026-08-15 reset:** the `calibration_runs` **and** `news`
tables (dropped — the Perplexity news feed is replaced by the richer daily
newspaper, and sentiment is now scored from the digest),
`simulation_runs.engine_version` / `ml_prediction` / `ml_confidence` (columns
dropped, old rows cleared — the record restarts under this structure),
`prices.buy_volume` / `sell_volume` / `buy_sell_ratio` (Binance-only taker split;
encoded provider identity, not market behavior). Input caches (prices,
sentiments, newspapers) keep their rows — they are data, not claims.

`simulation_runs` stays **append-only** (UUID PK, non-unique date index): a day
can hold multiple runs; the evaluator keeps the latest per day.

---

## 6. Scoring — simulation vs reality, nothing else

```mermaid
flowchart LR
    R[("simulation_runs")] --> E["evaluate\nbias vs realized move\n±1% band, 1d / 7d horizons"]
    P[("prices")] -- realized closes --> E
    E --> H["hit rate + directional rate\n+ confidence calibration buckets\n(n printed, no-credibility caveat < 30 days)"]
    E --> W["weekly-report\nday table · misses named by date\npending stays pending · 1 narrative call"]
```

No baselines, no model horse-race: the question each day is only *"the simulation
said X; the market then did Y."* The ±1% neutral band (`DIRECTION_THRESHOLD_PCT`)
is the single banding rule. Hit rates always print their denominator, and below 30
scored days every surface says the sample is not credible.

The no-backfill rule survives the reset: news searches have no published-before
filter, so a backdated run would leak hindsight. Missed days stay missed.

---

## 7. Surfaces

| Surface | What | Cost |
| :--- | :--- | :--- |
| `scripts/daily_run.py` (cron 18:05 + 21:00 retry) | paper → simulation → persist | ~$0.12/day |
| `main.py simulation / newspaper / metrics / evaluate / weekly-report / customer-report` | CLI | $0 except generation commands |
| Streamlit app (7 pages) | Home · Dashboard · Track Record · Market Metrics · Run Simulation · Customer Report · Weekly Report · Daily Newspaper | $0 to browse; spends are confirm-gated |
| Customer PDF (EN/TR/DE) | verdict + MM/GT tables + track record, from stored rows only | ~$0.01 |
| Weekly review PDF/MD | scored week + expert narrative | ~$0.01/week |

---

## 8. Where this goes next (direction, not commitments)

1. **Fix the measured defects in the simulation itself** — the whale/methodical
   constancy (35% of impact weight frozen) and the missing "no signal" branch in
   the vote. These are the two diagnosed causes of the audit's negative result.
2. **The fidelity experiment** — vary one newspaper section, hold the market
   constant, measure which archetypes move. The per-archetype slices make this a
   few days of work, and it converts narrated biases into measured ones.
3. **Chain memory** — carry yesterday's stances so the simulation has state and
   a "what changed since yesterday" delta.
4. **Ground the archetype shares** in on-chain cohort data instead of constants.

*For informational purposes only. Not financial advice.*
