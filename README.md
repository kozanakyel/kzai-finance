# KZAI — Behavioral Market Simulation

> **We don't predict the market. We simulate the people in it.**
>
> Thirty-six named people, minted from six behavioral archetypes, each with a
> wallet they carry forward, read their own pages of the day's curated newspaper
> and place an order. A ledger applies the orders at the real close, a computed
> market-maker book takes the other side, a computed payoff matrix says who is
> forced to act at a shock, and an analyst writes the morning note from those
> numbers. Every day lands in an append-only log, scored against what the market
> then actually did.

*No accuracy claims are made in this repository. For informational purposes
only. Not financial advice.*

---

## 1. The idea in five lines

1. A price chart is an output. The thing that produces it is a **crowd**: people
   with different money, psychology, horizons and information diets.
2. So we build the crowd: 36 people from six archetypes, each with a wallet,
   a reading habit, a loss tolerance, a patience, and a model that plays them.
3. A language model answers one question per person per day: *given who you
   are, what you hold and what you read, which of your rules fires, and how much
   do you move?* It returns an order, not an opinion.
4. **Arithmetic does the rest.** A ledger fills the orders, marks wallets to the
   real close, computes P&L and mood; aggregation turns the orders into dollar
   flows, a market-maker book and a payoff matrix. No language model votes.
5. The record is append-only and scored on money first: which cohort makes
   money, whether the book profits from the crowd, whether crowd activity tracks
   how much the market moves. Direction at ±1% is secondary and always carries
   its denominator.

The mission is realism, not prediction: keep making the simulated crowd behave
more like a real one, measurably, and publish the scoring either way.

---

## 2. How a day works

```mermaid
flowchart LR
    PX["prices\n45-day window\nyfinance → binance → ccxt"]
    NP["daily newspaper\n1 query-gen call → 6 searches\n(each fragile section has a fallback)\n→ 1 distillation → 6 sections"]
    SENT["sentiment\n1 call over the digest\n5 scores"]
    MTM["mark to market (0 LLM)\nyesterday's wallet at today's close\nP&L · drawdown · streak · regret · mood"]
    INP["36 inputs (0 LLM)\nme · market · sentiment · my_pages\nsocial · wallet · my_journal"]
    P36["36 persona calls\ngpt-5-mini · gpt-5-nano\ngpt-oss-120b · gpt-oss-20b\n→ trigger · order · journal"]
    LED["ledger (0 LLM)\ncapped order at the close\nfee · money conserved"]
    AGG["aggregate (0 LLM)\n$ flows · herding ×2\nMM book · payoff matrix\nverdict: neutral unless |flow| > 1%"]
    AN["analyst note\n1 gpt-5-mini call\nexplains the numbers, never votes"]
    DB[("crowd_runs · persona_days\nappend-only")]
    EV["crowd-evaluate ($0)\ncohort P&L · MM P&L\nactivity vs |move| · verdict + n"]

    PX --> MTM --> INP --> P36 --> LED --> AGG --> AN --> DB --> EV
    NP --> SENT --> INP
    NP --> INP
    DB -. "newest row per person = tomorrow's wallet and journal" .-> MTM
```

The scheduled run (`scripts/daily_run.py --skip-if-exists`, GitHub Actions at
03:17 Istanbul, right after the 00:00 UTC daily close, for the day that just
closed) runs the first three boxes and then the chain. Only the persona calls and the analyst
call touch a language model; everything else is arithmetic over stored rows, so
a stored day replays at $0 and a prompt or model change is a controlled
experiment. Missing inputs degrade honestly: no paper means every person reads
null pages, no sentiment row means null scores, a failed call is a HOLD stored
with the error.

Cost: about **$0.12 per symbol per day** (newspaper ~$0.09, 36 persona calls
~$0.025, analyst ~$0.003).

---

## 3. One person's day

```mermaid
sequenceDiagram
    participant L as ledger (core/crowd)
    participant C as chain
    participant M as this person's model
    participant DB as persona_days

    DB->>L: newest row: wallet after, journal
    L->>C: mark_to_market → wallet before (P&L, drawdown, streak, regret, mood)
    C->>C: build input: me · market · sentiment · my_pages (at reading depth) · social · wallet · my_journal
    C->>M: archetype system prompt + input JSON (sha256 stored)
    M-->>C: trigger · BUY/SELL/HOLD · size_pct · confidence · journal (own words)
    C->>L: apply_order (cap by archetype spec, fill at close, fee)
    L-->>C: wallet after · executed order
    C->>DB: append: wallet before · input hash · decision · order · wallet after · model · tokens · cost
```

The archetype prompt never contains a person; the person arrives in the user
message. That split is what lets six templates produce 36 different people, and
it is why the trigger a model names can be checked against the input afterwards
(802 of 804 numeric triggers matched on the 33-day replay).

Each archetype's prompt lists its triggers **in priority order** with numeric
conditions, a size cap that mirrors the ledger, and three worked examples with
wallet states. HOLD is the default; the model must name the trigger it acted on
or return `none`. Prompts: `ai/prompts/simulation/persona_prompts.py`.

---

## 4. The population

The six archetypes are templates. Head count follows population share, wallet
totals follow capital share (lognormal inside a cohort), and each person also
draws a loss tolerance, a patience, a leverage, a backstory, a reading depth per
section, and a model from the pool (stratified so every cohort spans at least
two models; the whale is pinned to the strongest).

| Archetype | People | Capital | Inner voice | Encoded bias |
| :--- | --: | --: | :--- | :--- |
| Cautious investor | 11 | 15% | *"I'd rather miss the move than take the drawdown."* | Ambiguity aversion · loss aversion |
| FOMO trader | 9 | 10% | *"It's already up — I'm getting left behind."* | Herd mentality · recency bias |
| Methodical investor | 7 | 30% | *"The thesis hasn't changed, so neither has the position."* | Deliberately bias-resistant |
| Speculator | 5 | 7% | *"The level breaks or it doesn't — I'm sized either way."* | Overconfidence · anchoring |
| Panic seller | 3 | 3% | *"Out now, think later."* | Loss aversion |
| Whale / accumulator | 1 | 35% | *"I accumulate while the crowd is selling."* | Largely bias-immune; fades the others |

**Who reads what.** Each person receives only their sections of the paper, at
their own depth (full section or headline). Everyone sees yesterday's whale
action as a public alert; social readers also see retail chatter as counts
("most FOMO traders bought yesterday"), never wallets.

| Archetype | macro | regulatory | market | geopolitical | technical | social |
| :--- | :-: | :-: | :-: | :-: | :-: | :-: |
| FOMO | | | hl | | hl* | full |
| Panic | | hl | | hl | | full |
| Speculator | | | hl | | full | hl* |
| Cautious | full | full | hl* | hl | | |
| Methodical | full | hl* | full | | full | |
| Whale | full | full | hl | hl* | hl* | |

`full` = whole section, `hl` = headline, `*` = varies per person.

**Measured on the 33-day replay of 2026-08-15 → 09-16** (a +20% month): FOMO
+15.7%, whale +13.9% with five distributions at the top, methodical +10.4%,
cautious +8.2%, panic +7.7%, speculators +0.7% from tight stops. That ordering
is what the behavioral literature predicts for a rally; nobody told the crowd.

---

## 5. What gets stored

| Table | Shape | Written by | Contents |
| :--- | :--- | :--- | :--- |
| `prices` | per-day upsert | runner step 1 | OHLCV + change% + intraday volatility |
| `daily_newspapers` | per-day upsert, today only | runner step 2 | digest (6 nullable sections) + queries + raw payload |
| `sentiments` | per-day upsert | runner step 3 | 5 scores + explanation, from the digest |
| `personas` | per-population upsert | population builder, once | archetype, model, traits, reading map, initial cash |
| `crowd_runs` | **append-only** (UUID PK) | crowd chain | $ flows, herding, MM book, payoff matrix, verdict, analyst note, cost |
| `persona_days` | **append-only** (UUID PK, FK → run) | crowd chain | per person: wallet before, input hash, decision, order, wallet after |
| `simulation_runs` | append-only, historical | nothing on a schedule | the six-archetype verdicts of July–September 2026 |

A day run twice has two rows; the evaluator and the next day's chain take the
newest. Inputs are upserts; verdicts are never rewritten. All tables run with
Row Level Security on and no policies.

---

## 6. What we score

```mermaid
flowchart LR
    R[("crowd_runs")] --> E["crowd-evaluate ($0)"]
    D[("persona_days")] --> E
    P[("prices")] -- real closes --> E
    E --> C["cohort P&L vs buy-and-hold"]
    E --> M["market-maker book P&L + fees"]
    E --> A["activity vs |next move|\nnet flow vs next move"]
    E --> V["verdict at ±1% · n · spread\n· always-neutral baseline"]
    E --> MD["per model: action shares\nfallbacks · latency · cost"]
```

Money first, direction second. A hit rate never appears without its
denominator and its spread; below 30 scored days every surface says the sample
is not credible. Statistics are nullable, never invented.

---

## 7. The analyst note

The retired chain had a market-maker agent and a game-theorist agent that
*narrated* the crowd and then *voted* on it. Now the market maker is a book and
the game theorist is a payoff matrix, both computed, and one analyst call
writes the morning note **from those numbers only**: what the book did and
wants, who the marginal buyer and seller are, where the stop cluster is thin or
thick, which direction is self-reinforcing, what changed since yesterday, and
two to four *conditions* to watch ("if −3%, these two speculators stop out for
$65k"). Every figure it writes must appear in its input; it makes no direction
call and no forecast. `main.py crowd-day` prints a day with the note and every
person's row.

---

## 8. Usage

```bash
# one-time
pip install -r requirements.txt
python -m alembic upgrade head          # schema at 20260917_0009

# daily (the scheduled task): prices → paper → sentiment → crowd (+ analyst note) → one result email
python scripts/daily_run.py --skip-if-exists          # add --no-mail to stay silent

# by hand
python main.py crowd --symbol BTCUSDT                                  # today, ~$0.03
python main.py crowd --replay-from 2026-08-15 --replay-to 2026-09-16   # replay stored days
python main.py crowd-day --symbol BTCUSDT --date 2026-09-17 --journals # $0: one day in full
python main.py crowd-evaluate --symbol BTCUSDT                         # $0: the record, scored
python main.py newspaper --symbol BTCUSDT                              # ~$0.09; reading is $0
python main.py metrics --symbol BTCUSDT                                # $0: stylized-facts statistics
streamlit run app/Home.py                                              # $0: Today / Record / People over stored rows
uvicorn api.main:app --port 8000                                       # $0: read-only API (bearer KZAI_API_KEY; /health is open)
# live: https://api.kzai.org  (docs at /docs; deployed from main by .github/workflows/deploy-api.yml, see deploy/)

# the 21 historical six-archetype rows (simulation_runs) stay scoreable
python main.py evaluate --symbol BTCUSDT                               # $0: legacy track record
```

Keys live in `.env`: `OPENAI_API_KEY`, `TAVILY_API_KEY`, `GROQ_API_KEY`,
`PERPLEXITY_API_KEY`, `SUPABASE_CONNECTION_STRING` (`XAI_API_KEY` optional; xAI
is unrouted while its credit is out). Prices need no key.

**Newspaper routing.** macro → Tavily news · regulatory → Groq Compound ·
market analysis → Perplexity Agent API `low` (fallback OpenAI web search) ·
geopolitical → Perplexity Agent API `fast` · technical → Groq Compound
(fallback Tavily news, last day) · social → Tavily over X, Reddit, StockTwits,
BitcoinTalk, YouTube, TradingView for the last day (fallback Perplexity Agent
API `low`, same domains). Papers are forward-only and cache-first; a section is
retried on its second route before it is allowed to be null.

---

## 9. Honesty rules

1. `crowd_runs` and `persona_days` are append-only; a day run twice adds rows,
   never rewrites them.
2. No backfill: a paper is created only for today, and a past day replays the
   paper stored on that day. Gaps stay gaps.
3. Statistics are nullable, never invented; a missing input is `null` plus a
   disclosed warning.
4. A rate never appears without its denominator and its spread.
5. Agents never raise; a failed call is a disclosed fallback.
6. Money is conserved on every ledger path; caps come from the archetype spec,
   not the model.
7. No language model votes on the verdict, and the analyst may not write a
   number that is not in its input.
8. Prompts live only in `ai/prompts/`; model names only in `AI_SETTINGS`.

---

## 10. History

- **v1, July → August 2026.** Six archetype agents, an LLM market maker and
  game theorist, a weighted vote. Scored 23.3% at one day against a 56.7%
  always-neutral baseline; confidence anti-calibrated. Published as
  [*When Six Agents Always Have an Opinion*](docs/paper/kzai-v1-postmortem-v1.0.pdf)
  with the data in [docs/notes/2026-08-14-reality-audit.md](docs/notes/2026-08-14-reality-audit.md).
  The bolt-ons (XGBoost, numeric engine, GA calibration) were removed on 2026-08-15.
- **Second window, 2026-08-15 → 09-15.** The reset chain's verdict turned out to
  be a template: the crowd sells, the market maker calls it short, the game
  theorist calls a bear trap, the vote prints bullish 0.60 vs 0.40. Eighteen of
  21 days bullish through a +20% month; 16 of 126 archetype decisions were buys.
- **Plan 015, 2026-09-17.** The ledgered crowd replaced the six-archetype chain
  in the daily pipeline ([docs/plans/015-ledgered-crowd.md](docs/plans/015-ledgered-crowd.md)).
  A 33-day replay reproduced the literature's cohort ordering; the live record
  starts 2026-09-17 from fresh wallets.
- **Plan 016, 2026-09-18.** The six-archetype chain, its report and PDF
  renderers and their commands (`analysis`, `report`, `simulation`,
  `weekly-report`, `customer-report`) were deleted, about 2,800 lines. The 21
  `simulation_runs` rows stay in the database and `main.py evaluate` still
  scores them; the code is in git history (last commit carrying it: `1d08b02`)
  and its behaviour in the post-mortem paper.

The living architecture document with diagrams is
[docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

---

## 11. Testing

```bash
python -m pytest                # free tier: $0, offline, deterministic
python -m pytest --run-db       # + real Supabase (rolled back)
python -m pytest --run-net      # + free external APIs
python -m pytest --run-cost     # + paid LLM calls (one persona per pool model)
```

---

*For informational purposes only. Not financial advice.*
