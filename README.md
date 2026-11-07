# KZAI — Behavioral Market Simulation

> **We don't predict the market. We simulate the people in it.**

Named people with wallets read the day's newspaper, place one order each, and a
ledger fills it at the real close. No language model votes on the result.

*For informational purposes only. Not financial advice. No accuracy claims.*

---

## 1. Architecture

```mermaid
flowchart TB
    subgraph MARKET["Market layer — knows coins"]
        PX["prices<br/>yfinance → Treg Tiingo → Treg Twelve Data"]
        NP["daily newspaper<br/>6 sections · search ladders · distilled"]
        SE["sentiment<br/>5 scores from the digest"]
    end

    subgraph SOCIETY["Society — knows people"]
        PE["38 people · 6 archetypes · 21 sub-types<br/>home folder: yaml · card · voice"]
        AT["attention draw · ties · feed<br/>memory · beliefs"]
    end

    subgraph ARENA["Arena — knows money"]
        RF["reflexes: stop · target · DCA · band"]
        LLM["one judgement call per awake person<br/>evidence · read · action · conviction"]
        LG["ledger: caps · fee · fill at close"]
        AG["aggregate: $ flows · MM book · payoff matrix · verdict"]
        AN["analyst note: explains, never votes"]
    end

    subgraph STORE["Postgres — append-only"]
        DB[("crowd_runs · persona_days<br/>persona_messages · persona_beliefs<br/>persona_tool_calls · crowd_run_audits")]
    end

    subgraph OUT["Surfaces"]
        API["read-only API<br/>api.kzai.org"]
        SITE["kzai.org"]
        MAIL["daily result email"]
        EV["crowd-evaluate ($0)"]
    end

    MARKET --> ARENA
    SOCIETY --> ARENA
    RF --> LLM --> LG --> AG --> AN --> DB
    DB --> API --> SITE
    DB --> MAIL
    DB --> EV
    DB -. "yesterday's wallet, words and beliefs" .-> SOCIETY
```

```mermaid
flowchart LR
    core["core/<br/>society · btc · analytics<br/>pure, no I/O, no LLM"]
    infra["infra/<br/>db · llm · providers · treg · mail"]
    ai["ai/<br/>society · btc · btc/news · evaluation"]
    api["api/ · scripts/ · main.py"]
    ai --> core
    ai --> infra
    infra --> core
    api --> ai
```

---

## 2. A day

```mermaid
flowchart LR
    PX["prices<br/>45-day window"]
    NP["newspaper<br/>1 query call → 6 searches → 1 distillation"]
    SENT["sentiment<br/>1 call"]
    MTM["mark to market (0 LLM)<br/>P&L · drawdown · streak · mood"]
    INP["per-person input (0 LLM)<br/>me · market · my_pages · feed<br/>wallet · standing orders · memory"]
    P36["judgement calls<br/>≈26 awake of 38 · Round A → B<br/>read-only tools ≤ 4"]
    LED["ledger (0 LLM)"]
    AGG["aggregate (0 LLM)<br/>neutral unless |flow| > 1%"]
    AN["analyst note<br/>1 call"]
    DB[("crowd_runs<br/>persona_days")]

    PX --> MTM --> INP --> P36 --> LED --> AGG --> AN --> DB
    NP --> SENT --> INP
    NP --> INP
    DB -. "newest row per person = tomorrow's wallet" .-> MTM
```

`scripts/daily_run.py --skip-if-exists` runs at 03:17 Istanbul (after the 00:00 UTC
close) for the day that just closed. Cost ≈ $0.15–0.35 per symbol per day; a stored
day replays at $0.

---

## 3. One person

```mermaid
sequenceDiagram
    participant DB as persona_days
    participant L as ledger
    participant C as chain
    participant M as model

    DB->>L: newest row: wallet, journal
    L->>C: mark to market
    L->>C: reflexes first: a stop, target, DCA or band that fires is the order (no call)
    C->>C: attention draw: asleep → HOLD, no call
    C->>M: stacked prompt (common → archetype → sub-type → card → beliefs → voice) + input JSON
    M-->>C: evidence · read · BUY/SELL/HOLD · conviction · post · DMs · journal
    C->>C: validator: every quote in its page, every number in the input — else repaired once, then flagged HOLD
    C->>L: apply order: conviction → own size table → archetype cap → fill at close → fee
    L-->>C: wallet after
    C->>DB: append row
```

---

## 4. The crowd

```mermaid
pie showData title Capital share by archetype (crowd-v2)
    "Whale" : 35
    "Methodical" : 30
    "Cautious" : 15
    "FOMO" : 10
    "Speculator" : 7
    "Panic" : 3
```

| Archetype | Heads | Inner voice | Bias |
| :--- | --: | :--- | :--- |
| Cautious | 11 | *"I'd rather miss the move than take the drawdown."* | ambiguity + loss aversion |
| FOMO | 9 | *"It's already up — I'm getting left behind."* | herd + recency |
| Methodical | 7 | *"The thesis hasn't changed, so neither has the position."* | bias-resistant |
| Speculator | 5 | *"The level breaks or it doesn't — I'm sized either way."* | overconfidence + anchoring |
| Panic | 3 | *"Out now, think later."* | loss aversion |
| Whale | 3 | *"I accumulate while the crowd is selling."* | fades the others |

| reads → | macro | regulatory | market | geopolitical | technical | social |
| :--- | :-: | :-: | :-: | :-: | :-: | :-: |
| FOMO | | | hl | | hl* | full |
| Panic | | hl | | hl | | full |
| Speculator | | | hl | | full | hl* |
| Cautious | full | full | hl* | hl | | |
| Methodical | full | hl* | full | | full | |
| Whale | full | full | hl | hl* | hl* | |

Words travel along edges; money never does.

```mermaid
flowchart LR
    subgraph DAY["the day — one judgement call each"]
        A["Round A<br/>feed leaders · news traders · whales"] -- "posts · DMs, same day" --> B["Round B<br/>everyone else"]
    end
    subgraph EVE["the evening — words only"]
        G["group round (talk)<br/>group messages, no orders"]
    end
    subgraph SUN["Sunday — words only"]
        R["reflect<br/>1–3 beliefs, each naming a fact from my own ledger"]
    end
    DAY --> EVE --> PM[("persona_messages")]
    SUN --> PB[("persona_beliefs")]
    PM -. "tomorrow's feed<br/>post → followers · DM → friend · group → group" .-> A
    PB -. "the beliefs layer of the prompt" .-> A
    PM --> T["/crowd/messages/{date}<br/>the timeline on kzai.org"]
```

---

## 5. Storage

```mermaid
erDiagram
    prices ||--o{ crowd_runs : "close of the day"
    daily_newspapers ||--o{ crowd_runs : "pages read"
    sentiments ||--o{ crowd_runs : "scores"
    personas ||--o{ persona_days : "one row per person per run"
    crowd_runs ||--|{ persona_days : "run_id"
    crowd_runs ||--o| crowd_run_audits : "rule check"
    crowd_runs ||--o{ persona_messages : "posts · DMs · group"
    crowd_runs ||--o{ persona_tool_calls : "queries"
    personas ||--o{ persona_beliefs : "Sunday reflection"

    prices { date date PK "per-day upsert" }
    daily_newspapers { date date PK "today only, never backfilled" }
    sentiments { date date PK "upsert" }
    personas { text population_id PK "synced from the home folders" }
    crowd_runs { uuid run_id PK "APPEND-ONLY" }
    persona_days { uuid id PK "APPEND-ONLY" }
```

Inputs are upserts. Runs are never rewritten: a day run twice has two rows and the
newest wins. Schema: `infra/db/models.py` + `alembic/versions/`.

---

## 6. Scoring

```mermaid
flowchart LR
    R[("crowd_runs")] --> E["crowd-evaluate ($0)"]
    D[("persona_days")] --> E
    P[("prices")] -- real closes --> E
    E --> C["cohort P&L vs buy-and-hold"]
    E --> M["market-maker book P&L"]
    E --> A["activity vs |next move|"]
    E --> V["verdict at ±1% · n · spread"]
```

Money first, direction second. Every rate carries its denominator. Statistics are
nullable, never invented.

---

## 7. Run it

```bash
pip install -r requirements.txt
python -m alembic upgrade head

python scripts/daily_run.py --skip-if-exists         # the scheduled day (--no-mail to stay silent)
python main.py crowd --symbol BTCUSDT                # today by hand
python main.py crowd-day --symbol BTCUSDT --date 2026-11-06 --journals   # $0: one day in full
python main.py crowd-evaluate --symbol BTCUSDT       # $0: the record, scored
python main.py newspaper --symbol BTCUSDT            # the paper only
python main.py personas-show crowd-v2                  # the roster
uvicorn api.main:app --port 8000                     # read-only API (bearer KZAI_API_KEY)
```

`.env`: `ANTHROPIC_API_KEY`, `TAVILY_API_KEY`, `PERPLEXITY_API_KEY`, `TREG_API_KEY`,
`SUPABASE_CONNECTION_STRING`, `RESEND_API_KEY`, `KZAI_API_KEY`. Models: `ai/config/ai_settings.py`.

```bash
python -m pytest               # free: $0, offline
python -m pytest --run-net     # + free external APIs
python -m pytest --run-db      # + real database
python -m pytest --run-cost    # + paid LLM calls
```

---

## 8. Papers

- [*When Six Agents Always Have an Opinion*](docs/paper/kzai-v1-postmortem-v1.0.pdf) — v1, the six-archetype vote (July–August 2026).
- [*Thirty-Six Personas, Six If-Statements*](docs/paper/v2/kzai-v2-postmortem-v1.0.pdf) — v2, the first ledgered crowd (September–October 2026).

The rules a session must keep are in [AGENTS.md](AGENTS.md).

*For informational purposes only. Not financial advice.*
