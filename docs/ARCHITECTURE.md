# KZAI — Architecture (reset 2026-08-15 · ledgered crowd 2026-09-17)

> **We don't predict the market. We simulate the people in it.**
> Core = the behavioral simulation. Nothing else.

This is the single living architecture document. Everything the project used to be
(XGBoost prediction, numeric population engine, GA calibration, engine versioning,
baseline scoring) was measured against reality and removed — the measurement is
preserved in [notes/2026-08-14-reality-audit.md](notes/2026-08-14-reality-audit.md).
What remains is the part that produces something no indicator can: **a crowd of
named people with money, reading the same day differently, whose orders a ledger
applies at the real close, and an honest daily log compared against what the market
then actually did.** The six-archetype chain that ran from July to September 2026 is
kept below as *legacy* — measured, retired from the schedule on 2026-09-17, and
replaced by the ledgered crowd of plan 015 (`plans/015-ledgered-crowd.md`).

---

## 1. What we are now

| Question | Answer |
| :--- | :--- |
| What is this? | A daily behavioral market simulation for BTC: 36 named people minted from six archetypes, each with a wallet carried forward, reading their own pages of the curated newspaper and placing orders that a ledger applies at the real close. |
| What does it output? | One `crowd_runs` row per day (dollar flows by heads and capital, computed market-maker book, computed payoff matrix, verdict that is neutral unless flow clears a margin) plus 36 `persona_days` rows (wallet before, hashed input, named trigger, order, wallet after). Append-only. |
| What is it compared against? | Real closes, on money first: cohort P&L, market-maker P&L, crowd activity vs realized |move|. Direction at ±1% is secondary and always carries its denominator. |
| What is it NOT? | Not a signal service, not a predictor, not financial advice. No accuracy claims. |
| What does it cost? | ~$0.11/day per symbol (newspaper ~$0.08 + 36 persona calls ~$0.025). Browsing and replay scoring are $0. |

---

## 2. System overview — one picture

```mermaid
flowchart TB
    subgraph INPUTS["Daily inputs (cache-first, per-day upserts)"]
        P["prices\nyfinance → binance → ccxt"]
        NP["daily newspaper\n6-source search + distill"]
        S["sentiments\n5 scores, scored FROM the digest"]
    end

    subgraph PEOPLE["personas (minted once per population)"]
        PERS["36 people from 6 archetypes\nhead count = population share\nwallets = capital share, lognormal inside a cohort\ntraits · reading depth · model"]
    end

    subgraph DAY["Crowd chain — one day (ai/chains/crowd_simulation_chain.py)"]
        MTM["Mark to market (0 LLM)\nyesterday's wallet at today's close\nP&L · drawdown · streak · regret · mood"]
        INP["Per-person input (0 LLM)\nme · market · sentiment · my_pages\nsocial · wallet · my_journal · sha256"]
        P36["36 persona calls (parallel, semaphore 10)\nordered triggers · caps · 3 examples\n→ trigger · action · size_pct · journal"]
        LED["Ledger (0 LLM)\ncapped order at the close · fee\nmoney conserved"]
        AGG["Aggregate (0 LLM)\n$ flows · herding ×2\nMM book takes the other side\npayoff matrix at ±3 / ±5%\nverdict: neutral unless |flow| > 1% of equity"]
        AN["Analyst note (1 gpt-5-mini call)\nexplains the book, the matrix, the cohorts\nnever votes, never forecasts"]
    end

    DB[("crowd_runs · persona_days\nappend-only · UUID PK")]
    EVAL["crowd-evaluate ($0)\ncohort P&L · MM P&L\nactivity vs |move| · verdict + n"]

    NP --> S
    INPUTS --> INP
    PERS --> MTM --> INP --> P36 --> LED --> AGG --> AN --> DB --> EVAL
    DB -. "latest persona_days row = today's starting wallet" .-> MTM
    P -. "real closes" .-> EVAL
```

Only the `P36` and `AN` boxes call a language model, and `AN` may not change a number.
Every other box is arithmetic over stored
rows, which is why a stored day replays at $0 and why a model or prompt change is a
controlled experiment: change one input block, replay, diff the orders.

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

Rules that keep it honest: **forward-only** (a paper is only created for the day that
just closed, by the run right after the 00:00 UTC close — a backdated search is hindsight), **cache-first** (the retry cron reads the stored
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

## 4. The crowd chain — sequence

```mermaid
sequenceDiagram
    participant ST as store (Supabase)
    participant CH as crowd chain
    participant P36 as 36 PersonaAgents (parallel)
    participant LED as core/crowd ledger + aggregate (0 LLM)

    CH->>ST: personas · prices(40d) · sentiment(day) · newspaper(day)
    CH->>ST: latest persona_days before day · latest crowd_run (MM book)
    ST-->>CH: rows (no session held past this point)
    CH->>LED: mark_to_market(prev state_after, close)
    LED-->>CH: state_before per person
    CH->>CH: build 7-block input per person (pages at reading depth, whale alert, retail chatter)
    par each person
        CH->>P36: system prompt (archetype) + input JSON
        P36-->>CH: trigger · action · size_pct · confidence · journal (or HOLD is_fallback)
    end
    CH->>LED: apply_order(state_before, decision, close, archetype spec)
    LED-->>CH: state_after · executed order (capped, fee)
    CH->>LED: aggregate_flows · update_market_maker · forced_flows · verdict_from_flow
    LED-->>CH: CrowdRunRecord
    CH->>ST: append crowd_run + 36 persona_days (one transaction, never rewritten)
```

Three invariants carry the design:

1. **No language model votes.** The verdict is net dollar flow against a margin;
   the market maker is a book, the game theorist is a payoff matrix, both computed.
2. **Money is conserved.** `cash + btc·price` before an order equals the same after
   it plus the fee, on every path; caps come from the archetype spec, not the model.
3. **Statistics are nullable, never invented.** A missing paper is `my_pages: null`
   and a warning; a person who never traded has a null P&L; a failed call is a
   HOLD with `is_fallback` and the error, never a silent hold.

### Legacy — the six-archetype chain (code removed 2026-09-18)

The chain that ran July → September 2026 (scenario oracle → six personality agents →
population math → LLM market maker → LLM game theorist → weighted vote) was retired from
the daily pipeline on 2026-09-17 and deleted from the codebase on 2026-09-18 (plan 016
stage 2), together with its report/PDF renderers and CLI commands. It went because its
verdict was a deterministic template: the crowd sells → market maker "crowded short" →
game theorist "bear trap" → weighted vote bullish 0.60 vs 0.40; 18 of 21 verdicts were
bullish through a +20% month. What remains: the `simulation_runs` table with its 21
rows, `core/domain/simulation_record.py`, the repository, and `ai/evaluation/track_record.py`
behind `main.py evaluate`, so the historical record stays scoreable. The archetype enum
and profiles (`ai/schemas/simulation/personality.py`) live on as the crowd's cohort
definitions. The code is in git history (last commit carrying it: `1d08b02`); the
analysis is in the post-mortem paper under `docs/paper/`.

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

### Plan 015 tables

```mermaid
erDiagram
    personas ||--o{ persona_days : "persona_code"
    crowd_runs ||--o{ persona_days : "run_id"
    personas {
        string population_id PK
        string persona_code PK
        string symbol
        string archetype
        string model_provider
        string model
        jsonb traits
        jsonb reads
        bool sees_whale_alert
        bool sees_retail_chatter
        float initial_cash_usd
        float initial_btc_fraction
    }
    crowd_runs {
        uuid run_id PK
        string population_id
        string symbol
        date simulation_date
        datetime generated_at
        string mode
        float close
        float buy_usd
        float sell_usd
        float net_flow_usd
        float flow_ratio
        float activity_ratio
        int heads_buy
        int heads_sell
        int heads_hold
        float headcount_herding
        float capital_herding
        string verdict
        float mm_inventory_btc
        float mm_equity_usd
        string trap_side
        float cost_usd
        jsonb forced_flows
        jsonb payload
    }
    persona_days {
        uuid id PK
        uuid run_id FK
        string persona_code
        date simulation_date
        string model
        string action
        string trigger
        bool is_fallback
        float order_usd
        float equity_after
        string input_hash
        float cost_usd
        jsonb state_before
        jsonb decision
        jsonb state_after
    }
```

How the tables fill on one day: `personas` is read (minted on first use and then
constant); `prices`, `sentiments` and `daily_newspapers` are read for the day; the
newest `persona_days` row per person before the day is read as the starting wallet;
the newest `crowd_runs` row before the day is read as the market-maker book; after
the persona calls, one `crowd_runs` row and 36 `persona_days` rows are appended in
one transaction. Nothing is updated in place. A day run twice has two rows; the
evaluator and the next day's chain both take the newest.

---

## 6. Scoring — money first, direction second

```mermaid
flowchart LR
    R[("crowd_runs")] --> E["crowd-evaluate\nlatest run per day"]
    D[("persona_days")] --> E
    P[("prices")] -- real closes --> E
    E --> C["cohort P&L (marked to close)\nvs buy-and-hold"]
    E --> M["market-maker book P&L\n+ fee income"]
    E --> A["activity vs |next move|\nnet flow vs next move"]
    E --> V["verdict at ±1% · n · spread\n· always-neutral baseline"]
    E --> MD["per model: action shares\nfallbacks · latency · cost"]
    L[("simulation_runs (legacy)")] --> LE["evaluate (legacy)\nbias vs realized move"]
    P -- real closes --> LE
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
| `scripts/daily_run.py` (cron 03:17 / 04:17 Istanbul, after the 00:00 UTC close) | prices → paper → sentiment → ledgered crowd + analyst note (plan 015) → persist; the six-archetype chain is no longer scheduled since 2026-09-17 | ~$0.12/day |
| `main.py crowd / crowd-day / crowd-evaluate / newspaper / metrics` | the current CLI; `crowd-day` prints a stored day with the analyst note and every person | $0 except `crowd` and `newspaper` |
| `main.py evaluate` | scores the 21 historical `simulation_runs` rows (six-archetype record; code removed 2026-09-18) | $0 |
| Read-only API (`api/`, plan 016 stage 3; live at `https://api.kzai.org` since 2026-09-18 on a 1 GB DigitalOcean droplet, FRA1, Docker + Caddy TLS, deployed by `deploy-api.yml` on pushes to main) | `GET /health`, `/crowd/latest`, `/crowd/days/{date}`, `/crowd/record`, `/crowd/people`, `/newspaper/{date}`; async FastAPI over `app/queries.py`, one bearer key, `Cache-Control` + per-process TTL cache, CORS for kzai.org; shipped in the repo `Dockerfile` with the runner | $0 — reads only |
| Streamlit app (3 pages, plan 016) | Home · Today (one stored crowd day with the analyst note and all 36 people) · Record (`evaluate_crowd` with denominators, equity vs buy-and-hold, MM book) · People (roster, reading map, latest wallets); queries in `app/services.py`, reused by the stage-3 API | $0 — the app has no write or spend path |

---

## 8. Where this goes next (direction, not commitments)

Plan 015 delivered the "no signal" branch, state carried day to day, and a crowd whose
largest member acts. What remains, in order:

1. **Store the social block per person** so the whale's fade-retail trigger can be
   checked mechanically like the numeric ones.
2. **The fidelity experiment** — replay a stored day with one newspaper section
   removed and measure which people move. Replays are $0 under the ledger.
3. **Closed loop** — let net flow move an internal price the crowd sees tomorrow, and
   score it with the stylized-facts distance in `core/analytics`.
4. **Retire the legacy chain and the Streamlit pages that read `simulation_runs`**
   once the crowd has a longer live record, in a separate change.
5. **Ground the archetype shares** in on-chain cohort data instead of constants.

*For informational purposes only. Not financial advice.*
