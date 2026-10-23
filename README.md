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
2. So we build the crowd: 38 people from six archetypes and 21 sub-types
   (population `btc-v2`, plan 019), each with a home folder in git, a wallet, a
   reading habit, standing orders, friends and a model that plays them. The
   36-person `btc-v1` record stays stored and scored.
3. A language model answers one question per awake person per day: *given who
   you are, what you hold, what you read and what your friends said, what do you
   do, with what evidence?* It returns a read, an action and a conviction; the
   person's own size table turns conviction into a percent. Stops, profit
   targets, DCA schedules and rebalancing bands fire in code before anyone is
   asked, and a person who does not look today is a stored HOLD with no call.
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
    INP["per-person inputs (0 LLM)\nme · market · sentiment · my_pages · feed\nwallet · standing orders · my_experience · my_journal\nreflexes and the attention draw run here"]
    P36["persona judgement calls (≈26 awake of 38)\nall on claude-haiku-5-5\nRound A → Round B · read-only tools ≤ 4\n→ evidence · read · action · conviction · post · DMs"]
    LED["ledger (0 LLM)\ncapped order at the close\nfee · money conserved"]
    AGG["aggregate (0 LLM)\n$ flows · herding ×2\nMM book · payoff matrix\nverdict: neutral unless |flow| > 1%"]
    AN["analyst note\n1 claude-sonnet-5-5 call\nexplains the numbers, never votes"]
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

Cost: about **$0.15–0.35 per symbol per day** (newspaper ~$0.09; the judgement
calls measured $0.047 a day on the stage 3 gate; evening talk and the Sunday
reflection add cents; Tavily is capped at 25 searches ≈ $0.20; analyst ~$0.003).

---

## 3. One person's day

```mermaid
sequenceDiagram
    participant L as ledger (core/btc)
    participant C as chain
    participant M as this person's model
    participant DB as persona_days

    DB->>L: newest row: wallet after, journal
    L->>C: mark_to_market → wallet before (P&L, drawdown, streak, regret, mood)
    L->>C: reflexes first: a stop, target, DCA or band that applies is the day's order (no call)
    C->>C: attention draw (seeded): asleep → HOLD, no call, a stored row
    C->>C: build input: me · market · sentiment · my_pages · feed · wallet · my_standing_orders · my_experience · my_journal · tool_results
    C->>M: stacked system prompt (common → archetype → sub-type → card → beliefs → voice + task) + input JSON (sha256 stored)
    M-->>C: evidence · read · BUY/SELL/HOLD · conviction · standing_orders · post · dms · journal (own words)
    C->>C: validator: every quote in the named page, every number in the input; one repair, then a flagged HOLD
    C->>L: apply_order (conviction → the person's own size; caps by archetype spec, fill at close, fee)
    L-->>C: wallet after · executed order
    C->>DB: append: wallet before · input hash · decision · order · wallet after · model · tokens · cost
```

The shared layers (common rules, archetype base, sub-type) never contain a
person; the person is their own `card.md`, their beliefs and their `voice.md`,
read from a home folder under `ai/prompts/simulation/personas/<population>/<CODE>/`
and synced into the `personas` table. Six bases, 21 sub-type files and one card
each are what make 38 different people, and the evidence a model names is
checked against the input afterwards: a quote must be in the page it cites, a
number in the field it names, or the answer is repaired once and then stored as
a flagged HOLD.

The `btc-v1` population (36 people, 2026-09-17 → 2026-10-03) ran the older
checklist prompts (`ai/btc/checklist_prompts.py`): triggers in
priority order with numeric conditions. A frozen copy of that rule table
(`ai/evaluation/checklist_audit.py`) still audits every run — on `btc-v1` it
reproduced 719 of 719 decisions, which is why plan 019 exists. Design and
measurements: `docs/plans/019-persona-agents.md`.

---

## 4. The population

The six archetypes are templates; the 21 sub-types inside them say what kind of
FOMO trader or whale someone is. In `btc-v2` the head counts are explicit (FOMO 9,
methodical 7, whale 3, cautious 11, speculator 5, panic 3 = 38), wallet totals
follow capital share (the three whales split the old whale's capital 50/30/20),
and each person's folder fixes their stop, target, DCA or rebalancing band, their
size table, their attention, their tools, who they follow and who their friends
are. The table below is the `btc-v1` roster; `main.py personas-show btc-v2`
prints the current one.

| Archetype | People | Capital | Inner voice | Encoded bias |
| :--- | --: | --: | :--- | :--- |
| Cautious investor | 11 | 15% | *"I'd rather miss the move than take the drawdown."* | Ambiguity aversion · loss aversion |
| FOMO trader | 9 | 10% | *"It's already up — I'm getting left behind."* | Herd mentality · recency bias |
| Methodical investor | 7 | 30% | *"The thesis hasn't changed, so neither has the position."* | Deliberately bias-resistant |
| Speculator | 5 | 7% | *"The level breaks or it doesn't — I'm sized either way."* | Overconfidence · anchoring |
| Panic seller | 3 | 3% | *"Out now, think later."* | Loss aversion |
| Whale / accumulator | 1 | 35% | *"I accumulate while the crowd is selling."* | Largely bias-immune; fades the others |

**Who reads what.** Each person receives only their sections of the paper, at
their own depth (full section or headline). In `btc-v2` the census lines are
gone: influence travels along edges people actually have — a post reaches its
author's followers, a DM its named friend, a group message the group — and
Round A (the feed leader, the news traders, the whales) is read by Round B the
same day. `btc-v1` saw yesterday's whale action as a public alert and retail
chatter as counts.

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
uvicorn api.main:app --port 8000                                       # $0: read-only API (bearer KZAI_API_KEY; /health is open)
# live: https://api.kzai.org  (docs at /docs; deployed from main by .github/workflows/deploy-api.yml, see deploy/)

# the 21 historical six-archetype rows (simulation_runs) stay scoreable
python main.py evaluate --symbol BTCUSDT                               # $0: legacy track record
```

Keys live in `.env`: `ANTHROPIC_API_KEY`, `TAVILY_API_KEY`, `PERPLEXITY_API_KEY`,
`SUPABASE_CONNECTION_STRING` (`OPENAI_API_KEY` and `XAI_API_KEY` optional: their adapters
stay in the repo, no daily call uses them). Prices need no key.

**Models (all Claude since 2026-10-18; read `ai/config/ai_settings.py` for the truth).**
Personas Haiku 5.5 · newspaper queries, digest and web-search fallback Haiku 5.5 at low effort ·
sentiment Sonnet 5.5 at medium effort · analyst note Sonnet 5.5 · persona onboarding Sonnet 5.5.
Groq was removed on 2026-10-08; OpenAI was unrouted on 2026-10-18
(`docs/notes/2026-10-18-openai-to-claude.md`).

**Newspaper routing.** macro → Tavily news · regulatory → Tavily news, last week
(fallback Claude web search) · market analysis → Perplexity Agent API `low` (fallback
Claude web search) · geopolitical → Perplexity Agent API `fast` · technical → Tavily
news, last day (fallback Claude web search) · social → Tavily over X, Reddit, StockTwits,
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
8. Prompts live with their layer (`ai/society`, `ai/btc`; persona texts in
   `ai/prompts/simulation/personas/`); model names only in `AI_SETTINGS`.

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
- **2026-10-07.** The Streamlit app (`app/`) was deleted: the kzai.org site
  reads the API and the daily result email carries the day, so it had no
  readers left. Its query layer moved to `api/queries.py`; the March 2026
  PDF reports under `outputs/reports/` went with it.
- **v2 post-mortem, 2026-10-07.** The ledgered crowd's live window
  (2026-09-17 → 10-03, population `btc-v1`) and why plan 019 replaced it:
  611 of 611 decisions reproduced by the prompts' own rule table, sizes copied
  from the worked examples, 6 of 17 days frozen at 36 HOLD. Published as
  [*Thirty-Six Personas, Six If-Statements*](docs/paper/v2/kzai-v2-postmortem-v1.0.pdf);
  every number regenerates from production with
  `docs/paper/v2/figures/make_figures.py`.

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
