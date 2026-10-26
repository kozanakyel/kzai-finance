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
| What is this? | A daily behavioral market simulation for BTC: 38 named people from six archetypes and 21 sub-types (population `btc-v2`, plan 019), each with a home folder, a wallet carried forward, standing orders that fire in code, friends whose posts they read, a memory of their own trades, and a judgement call that must cite its evidence. A ledger applies every order at the real close. The 36-person `btc-v1` record (2026-09-17 → 10-03) stays stored and scored. |
| What does it output? | One `crowd_runs` row per day (dollar flows by heads and capital, heads asleep, belief balance beside the verdict, computed market-maker book, computed payoff matrix from each person's own standing orders, verdict that is neutral unless flow clears a margin) plus one `persona_days` row per person (wallet before, hashed input, decision with evidence, order and its source, wallet after), the day's `persona_messages`, every `persona_tool_calls` row, and on Sundays `persona_beliefs`. Append-only. |
| What is it compared against? | Real closes, on money first: cohort P&L, market-maker P&L, crowd activity vs realized |move|. Direction at ±1% is secondary and always carries its denominator. |
| What is it NOT? | Not a signal service, not a predictor, not financial advice. No accuracy claims. |
| What does it cost? | ~$0.15–0.35/day per symbol (newspaper ~$0.08; judgement calls measured $0.047/day on the stage 3 gate; talk and reflection cents; Tavily capped at 25 searches ≈ $0.20). Browsing and replay scoring are $0. |


### Code layers (2026-10-23)

```text
core/society/  people: ties, attention draw, words, memory      pure, no money
core/btc/      wallets, ledger, reflexes, verdict, BTC alarm    pure  -> core/society
ai/society/    folders, prompt stack, grounding, talk/reflect   -> core/society
ai/btc/        daily chain, decide, tools, analyst, population  -> core/* + ai/society
ai/btc/news/   prices, the daily newspaper, sentiment           -> core/* + infra
```
The society layer never imports the arena. The `personas` table and `persona.yaml`
still carry BTC fields (wallet, archetype, reads), so `Persona` and `PersonaSpec`
live in `core/btc`; the split moved code only — no table, column or population changed.
Since plan 020 stage A a person without a stake is `core/society`'s `Person` (`Persona` extends it with the BTC stake) and the belief roll-up is `core/society/aggregate.py::belief_balance`, which the BTC arena feeds with equity and cash; no stored number changed.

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
        PERS["38 people from 6 archetypes · 21 sub-types\nhome folder per person: yaml · card · voice\nreflexes · sizes · attention · tools · social graph\nsynced into personas by personas-sync"]
    end

    subgraph DAY["Crowd chain — one day (ai/btc/chain.py)"]
        MTM["Mark to market (0 LLM)\nyesterday's wallet at today's close\nP&L · drawdown · streak · regret · mood"]
        REF["Reflexes · deposits · attention (0 LLM)\nstop · target · DCA · band fill without a call\nasleep = HOLD, no call, a stored row"]
        INP["Per-person input (0 LLM)\nme · market · sentiment · my_pages · feed\nwallet · standing orders · my_experience · my_journal · sha256"]
        P36["Judgement calls, Round A then Round B (≈26 awake of 38)\nstacked prompt · validator\n→ evidence · read · action · conviction · post · DMs"]
        TOOLS["Read-only tools (≤ 4 per decision)\nread_section · price_history · my_history · read_feed\nweb_search = Tavily, live only, results stored"]
        EVE["Evening group round (talk, words only)\ngroup messages for tomorrow's feed"]
        LED["Ledger (0 LLM)\ncapped order at the close · fee\nmoney conserved · standing orders armed for tomorrow"]
        REFL["Sunday reflection (reflect, words only)\nbeliefs written from my own ledger facts"]
        AGG["Aggregate (0 LLM)\n$ flows · herding ×2 · heads asleep\nMM book takes the other side\npayoff matrix from each person's own standing orders\nverdict: neutral unless |flow| > 1% of equity\nbelief balance + pent-up demand beside it"]
        AN["Analyst note (1 claude-sonnet-5-5 call)\nexplains the book, the matrix, the cohorts\nnever votes, never forecasts"]
        AUD["Checklist audit (0 LLM)\nwould the old rule table give the same order?"]
    end

    DB[("crowd_runs · persona_days\npersona_tool_calls · persona_messages\npersona_beliefs · crowd_run_audits\nappend-only · UUID PK")]
    EVAL["crowd-evaluate ($0)\ncohort P&L · MM P&L · reflex orders · asleep\nactivity vs |move| · verdict + n"]
    GATE["scripts/agency_gate.py (replay)\nrule reproducibility · test-retest\nablation · card swap · grounding"]

    NP --> S
    INPUTS --> INP
    PERS --> MTM --> REF --> INP --> P36 --> EVE --> LED --> REFL --> AGG --> AN --> DB --> EVAL
    P36 <-.-> TOOLS
    DB --> AUD --> DB
    DB --> GATE
    DB -. "latest persona_days row = today's starting wallet\nmessages = tomorrow's feed · beliefs = next week's stack" .-> MTM
    P -. "real closes" .-> EVAL
```

Only the `P36` and `AN` boxes call a language model (plus `EVE` and `REFL`, which produce words only), and `AN` may not change a number.
Every other box is arithmetic over stored
rows, which is why a stored day replays at $0 and why a model or prompt change is a
controlled experiment: change one input block, replay, diff the orders.

---

## 3. The newspaper pipeline (plan 014 — the input layer's centerpiece)

```mermaid
flowchart LR
    QG["Query generator\n1 Haiku 5.5 call → 6 themed queries\n+ 2-4 short TinyFish queries per news section"]
    subgraph SEARCH["6 parallel ladders — first usable rung wins"]
        T1["macro_economic → Tavily → TF → KE → EX → Claude web"]
        T2["regulatory_political → Tavily week → TF → KE → EX → Claude web"]
        T3["market_analysis → Perplexity agent → Tavily day → TF → KE → EX → Claude web"]
        T4["geopolitical_global → Perplexity agent → Tavily day → TF → KE → EX"]
        T5["technical_trading → Tavily day → TF → KE → EX → Claude web"]
        T6["social_pulse → two pages: Tavily social + X top posts (TikHub → AnyAPI); Perplexity only if both fail"]
    end
    D["Distillation\n1 Haiku 5.5 call → 6 nullable themed sections"]
    T[("daily_newspapers\nper-day upsert\nqueries = audit trail\ndigest = distilled sections")]

    QG --> SEARCH --> D --> T
```

Rules that keep it honest: **forward-only** (a paper is only created for the day that
just closed, by the run right after the 00:00 UTC close — a backdated search is hindsight), **cache-first** (the retry cron reads the stored
paper instead of paying twice), **enrichment never dependency** (a missing paper
sets `newspaper_digest: null` + a context warning; the simulation still runs),
**self-healing** (failed distillation re-distills from the stored raw payload at $0).
Each section is a ladder where the first usable rung wins. TF, KE and EX are TinyFish
(free, our key, the query call's short queries, the date as a filter), Keenable and Exa,
called through the Treg gateway (`infra/services/treg_service.py`, since 2026-10-18). A Treg
rung needs three articles dated inside the section's window, and each stored source names
the rungs it fell through (`rungs_tried`). See `docs/notes/2026-10-18-treg-evaluation.md`.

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
    participant P36 as PersonaAgents (Round A, then Round B, parallel inside a round)
    participant TL as read-only tools (Tavily live only)
    participant LED as core/btc ledger + aggregate (0 LLM)

    CH->>ST: personas (btc-v2, synced from the home folders) · prices(40d) · sentiment(day) · newspaper(day)
    CH->>ST: latest persona_days before day · latest crowd_run (MM book) · yesterday's messages · latest beliefs
    ST-->>CH: rows (no session held past this point)
    CH->>LED: mark_to_market(prev state_after, close)
    LED-->>CH: state_before per person
    CH->>LED: deposits · re-arm and evaluate standing orders · attention draw (no model)
    LED-->>CH: reflex / schedule orders · who is asleep (HOLD row, no call)
    CH->>CH: build the ten-block input per awake person (pages at reading depth, feed from the social graph, my_experience)
    par each Round A person, then each Round B person with Round A's posts and DMs in the feed
        CH->>P36: stacked system prompt (common → archetype → sub-type → card → beliefs → voice + decide task) + input JSON
        opt up to 4 tool calls
            P36->>TL: read_section · price_history · my_history · read_feed · web_search
            TL-->>P36: result (stored, a replay re-reads it and never searches)
        end
        P36-->>CH: evidence · read · action · conviction · standing_orders · post · dms · journal (validated, or a flagged HOLD)
    end
    CH->>P36: evening group round (talk task, words only)
    P36-->>CH: group messages for tomorrow's feed
    CH->>LED: apply_order(state_before, decision, close, the person's own caps) · arm new standing orders
    LED-->>CH: state_after · executed order (capped, fee) · order_source
    opt Sunday
        CH->>P36: reflect task over my week's ledger facts
        P36-->>CH: beliefs (read into the stack from Monday)
    end
    CH->>LED: aggregate_flows · update_market_maker · forced_flows · verdict_from_flow · belief_balance
    LED-->>CH: CrowdRunRecord
    CH->>CH: analyst note (1 call, explains, never votes)
    CH->>ST: append crowd_run + one persona_days row per person (one transaction, never rewritten)
    CH->>ST: then persona_tool_calls · persona_messages · persona_beliefs (Sunday) · crowd_run_audits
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
and profiles (`ai/btc/personality.py`) live on as the crowd's cohort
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

### Crowd tables (plan 015, extended by plan 019)

```mermaid
erDiagram
    personas ||--o{ persona_days : "persona_code"
    crowd_runs ||--o{ persona_days : "run_id"
    crowd_runs ||--o{ persona_tool_calls : "run_id"
    crowd_runs ||--o{ persona_messages : "run_id"
    crowd_runs ||--o{ persona_beliefs : "run_id (Sundays)"
    crowd_runs ||--o{ crowd_run_audits : "run_id"
    personas ||--o{ persona_tool_calls : "persona_code"
    personas ||--o{ persona_messages : "sender"
    personas ||--o{ persona_beliefs : "persona_code"
    personas {
        string population_id PK
        string persona_code PK
        string symbol
        string archetype
        string subtype "plan 019"
        string home_path "plan 019"
        string card_hash "plan 019"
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
        int heads_asleep "plan 019"
        float deposits_usd "plan 019"
        int n_reflex_orders "plan 019"
        float belief_balance "plan 019"
        float pent_up_buy_usd "plan 019"
        float pent_up_sell_usd "plan 019"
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
        string order_source "plan 019: decision | reflex | schedule | asleep"
        string round "plan 019: A | B"
        string read "plan 019"
        string conviction "plan 019"
        jsonb evidence "plan 019"
        bool grounding_ok "plan 019"
        int n_tool_calls "plan 019"
        float deposit_usd "plan 019"
        bool is_fallback
        float order_usd
        float equity_after
        string input_hash
        float cost_usd
        jsonb state_before
        jsonb decision
        jsonb state_after
    }
    persona_tool_calls {
        uuid id PK
        uuid run_id FK
        string population_id
        string persona_code
        date simulation_date
        string tool
        jsonb arguments
        text result
        bool ok
        int n_results
        int n_dropped_after_close
        float cost_usd
    }
    persona_messages {
        uuid id PK
        uuid run_id FK
        string population_id
        date simulation_date
        string round "A | B | evening"
        string sender
        string kind "post | dm | group"
        string recipient
        string text
        uuid reply_to
        bool grounded
    }
    persona_beliefs {
        uuid id PK
        uuid run_id FK
        string population_id
        string persona_code
        date simulation_date
        string text
        text from_fact
        text note
    }
    crowd_run_audits {
        uuid run_id PK
        string rule_version PK
        string population_id
        date simulation_date
        int n_people
        int n_evaluated
        int n_match
        float match_share
        int n_judgement
        int n_rule_trades
        int n_llm_trades
        int n_can_buy
        int n_can_sell
        float cash_share
        jsonb details
    }
```

How the tables fill on one day: `personas` is read (minted on first use and then
constant); `prices`, `sentiments` and `daily_newspapers` are read for the day; the
newest `persona_days` row per person before the day is read as the starting wallet;
the newest `crowd_runs` row before the day is read as the market-maker book; after
the persona calls, one `crowd_runs` row and one `persona_days` row per person (38 in
`btc-v2`, asleep and reflex rows included) are appended in one transaction, then the
day's `persona_tool_calls`, `persona_messages` and, on Sundays, `persona_beliefs`, and
the derived `crowd_run_audits` row. Nothing is updated in place. A day run twice has two rows; the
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
    E --> RX["per cohort: reflex orders · heads asleep"]
    AU[("crowd_run_audits")] --> G["agency gate (replay)\nrule reproducibility · test-retest · person ICC\nablation · card swap · grounding share"]
    D --> G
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
| Read-only API (`api/`, plan 016 stage 3; live at `https://api.kzai.org` since 2026-09-18 on a 1 GB DigitalOcean droplet, FRA1, Docker + Caddy TLS, deployed by `deploy-api.yml` on pushes to main) | `GET /health` (liveness only: no database read since 2026-10-26 — the per-minute Docker healthcheck reading every stored run was ~65% of the Supabase egress), `/crowd/latest`, `/crowd/days/{date}` (people with read, conviction and evidence, payoff, note, rule check, belief line, the day's messages), `/crowd/record` (archetype and sub-type cohorts, net of deposits), `/crowd/people` (wallets, beliefs, recent words, who they know), `/crowd/messages/{date}`, `/crowd/beliefs`, `/crowd/tool-calls/{date}` (queries and counts, never the result text), `/newspaper/{date}`; async FastAPI over `api/queries.py`, one bearer key, `Cache-Control` + per-process TTL cache, CORS for kzai.org; keys are only ever added (plan 019 stage 7; the one exception is `/health`, cut to `status`, `version`, `server_time` on 2026-10-26) | $0 — reads only |
| kzai.org site | reads the API above; replaced the Streamlit app (plan 016 stage 1), which was removed on 2026-10-07 | $0 |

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
4. ~~**Retire the legacy chain and the Streamlit pages that read `simulation_runs`**~~
   Done: the chain went on 2026-09-18 (plan 016 stage 2), the Streamlit app on
   2026-10-07.
5. **Ground the archetype shares** in on-chain cohort data instead of constants.

*For informational purposes only. Not financial advice.*
