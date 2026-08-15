# KZAI — Behavioral Market Simulation

> **We don't predict the market. We simulate the people in it.**
>
> Six behavioral investor archetypes read the same day's curated newspaper and
> market context, a simulated market maker and a game theorist interrogate
> their aggregate, and the verdict lands in an append-only log — scored, day
> by day, against what the market then actually did.

---

## The idea

A price chart is an *output*. The thing that produces it is a **crowd**:
people with different amounts of money, different psychology, different time
horizons, and — crucially — different information diets, all reacting to the
same day differently. Most tools flatten that crowd into an indicator. KZAI
builds the crowd instead.

Every day the system assembles a market population and lets it think:

- a **FOMO trader** skims the social feed and chases whatever moved,
- a **methodical investor** reads the macro column and refuses to be rushed,
- a **whale** reads regulation and accumulates into other people's fear,
- a **panic seller** sees one bad headline and is already gone,

…and then two adversarial layers interrogate what the crowd just did: a
**simulated market maker** asks *where is the crowd exposed, where would
liquidity get hunted*, and a **game theorist** asks *who profits if price
moves each way — who is walking into a trap*. The result is never a bare
arrow: it is a pressure read, a trap probability, scenarios, and an explicit
invalidation condition, persisted append-only and scored against the next
real close.

**The mission is realism, not prediction.** This is a research vehicle: the
goal is to keep making the simulated crowd behave more like a real market
crowd — measurably — and to publish the scoring either way. The project's
first observation window ended in an honestly-published negative result
(the audit below), the weak components were cut, and the simulation core is
now being developed in exactly the directions that audit pointed to.

**Core = the simulation. Nothing else.** On 2026-08-15 the project was reset
around that sentence: the XGBoost prediction model, the numeric population
engine, the GA calibration, engine versioning, and the standalone news feed
were all removed after a measured audit showed they carried no information.
The full audit — including why the earlier prediction layer failed — is at
[docs/notes/2026-08-14-reality-audit.md](docs/notes/2026-08-14-reality-audit.md),
and the living architecture document with diagrams is
[docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

📄 **The v1 post-mortem is published as a paper:**
[*When Six Agents Always Have an Opinion: an Honest Negative Result from an
LLM-Based Behavioral Market Simulation*](https://github.com/kozanakyel/kzai-finance/blob/main/docs/paper/kzai-v1-postmortem-v1.0.pdf)
(PDF · report v1.0 · observation window 2026-07-13 → 2026-08-13). Summary of
why v1 failed is in [Why v1 failed](#why-v1-failed--the-post-mortem-paper)
below.

*No accuracy claims are made in this repository. For informational purposes
only. Not financial advice.*

---

## The population — six minds, two distributions

The central design fact: **population share is not capital share.** The crowd
is counted twice — once by heads, once by money — and price impact follows
the money:

```
market_impact = capital_share × confidence
```

| Archetype | People | Capital | Money/person | Inner voice | Encoded bias |
| :--- | --: | --: | --: | :--- | :--- |
| **Cautious Investor** | 30% | 15% | 0.5× | *"I'd rather miss the move than take the drawdown."* | Ambiguity aversion (Ellsberg) · loss aversion |
| **FOMO Trader** | 25% | 10% | 0.4× | *"It's already up 12% — I'm getting left behind."* | Herd mentality (Asch) · recency bias |
| **Methodical Investor** | 20% | 30% | 1.5× | *"The thesis hasn't changed, so neither has my position."* | Deliberately bias-resistant |
| **Speculator** | 15% | 7% | 0.5× | *"The level breaks or it doesn't — I'm sized either way."* | Overconfidence (Odean) · anchoring |
| **Panic Seller** | 7% | 3% | 0.4× | *"Out now, think later."* | Loss aversion (Kahneman–Tversky) |
| **Whale / Accumulator** | 3% | 35% | **11.7×** | *"I accumulate while the crowd is selling."* | Largely bias-immune; exploits the others |

The Whale is one participant in thirty-three and **more than a third of the
money**. When five small cohorts buy and the whale sells, a headcount gauge
reads "bullish crowd" while the capital gauge reads "distribution" — and that
divergence is precisely what a liquidity hunt feeds on. KZAI measures herding
**twice** (by heads and by capital) and treats the split as the signal.

Each archetype also carries a numeric sensitivity vector that shapes what it
even pays attention to:

| Archetype | risk | news | technical | sentiment |
| :--- | --: | --: | --: | --: |
| FOMO Trader | 0.85 | 0.95 | 0.30 | 0.90 |
| Methodical Investor | 0.30 | 0.50 | 0.80 | 0.40 |
| Whale / Accumulator | 0.40 | 0.70 | 0.90 | 0.50 |
| Cautious Investor | 0.15 | 0.60 | 0.50 | 0.50 |
| Speculator | 0.90 | 0.40 | 0.95 | 0.60 |
| Panic Seller | 0.95 | 0.90 | 0.20 | 0.95 |

Read the pattern: the FOMO trader is nearly blind to charts (0.30) and
maximally wired to news and mood; the whale is the mirror image. That
asymmetry is why the same day's paper produces six different decisions.

### Differential information exposure — who reads which pages

The archetypes don't just *weigh* information differently — they **see**
different information. Each cohort receives only its own sections of the
daily six-theme newspaper; the slice is mechanical, not narrated:

| Archetype | Reads |
| :--- | :--- |
| FOMO Trader | social_pulse · market_analysis |
| Methodical Investor | macro_economic · technical_trading · market_analysis |
| Whale / Accumulator | macro_economic · regulatory_political |
| Cautious Investor | regulatory_political · macro_economic · geopolitical_global |
| Speculator | technical_trading · market_analysis |
| Panic Seller | social_pulse · regulatory_political · geopolitical_global |

The FOMO trader *literally cannot see* the macro column. Real cohorts differ
because they read different pages of the same paper — here that is a
manipulable experimental variable, not a metaphor.

---

## The daily flow

```mermaid
flowchart LR
    NP["Daily newspaper\n1 query-gen call → 6 parallel searches\n→ 1 distillation call → 6 themed sections"]
    SENT["Sentiment scores\n1 call over the digest\n5 scores, stored daily"]
    CTX["SimulationContext\nprice + RSI + stats + sentiment\n+ per-archetype newspaper slices"]
    SIM["Simulation chain — 9 LLM calls\nscenario oracle → 6 personalities\n→ population math (0 LLM)\n→ market maker → game theorist\n→ weighted vote (0 LLM)"]
    DB[("simulation_runs\nappend-only")]
    EVAL["evaluate / weekly-report\nverdict vs realized close\n±1% band, 1d / 7d"]

    NP --> SENT --> CTX --> SIM --> DB --> EVAL
    NP --> CTX
```

- **The newspaper is the input layer.** Six themed queries route 1:1 to six
  search tools (Tavily, Groq Compound, OpenAI Web, Perplexity Sonar, xAI Web,
  xAI X); the distilled digest is stored per day and sliced per archetype.
  Papers are forward-only (a backdated search is hindsight) and cache-first.
- **Sentiment is derived from the newspaper.** The five daily scores
  (politics / fed / trader / bitcoin / overall) are scored from the digest,
  stored in `sentiments`, fed to the personalities, and surfaced in the daily
  and weekly reports and the dashboard.
- **LLMs judge, math aggregates.** The population aggregation and the final
  weighted vote make zero LLM calls — every verdict is reproducible from its
  stored inputs. A language model may phrase the reasoning; it cannot bend
  the numbers.
- **Scoring is one question per day.** The simulation said X; the market then
  did Y. No baseline models, no versioning apparatus — hit rates always print
  their denominator, and below 30 scored days every surface says the sample
  is not credible. Statistics are nullable, never invented. Missed days stay
  missed (no backfill — it would leak hindsight).

## Toward a more realistic simulation

The reset was not a retreat — it narrowed the project to the one question
worth answering: *how close can a simulated crowd get to a real one?* The
first observation window already produced the map. The development line, in
order:

1. **Unfreeze the heavy agents.** The audit's sharpest structural finding:
   the Methodical Investor chose HOLD in 31 of 31 runs and the Whale — 35% of
   all price impact — moved once. A population whose largest member never
   acts cannot transmit information. Prompt and decision-rule work to give
   every cohort a genuine action distribution is priority one.
2. **A real "no signal" branch.** Six LLM minds always produce opinions, and
   the weighted vote converts opinions into direction. The vote needs the
   structural ability to say *"nothing is happening today"* with real
   probability mass — the honest answer on most days of a flat market.
3. **The fidelity experiment.** Hold the market constant, swap one newspaper
   section, and measure which archetypes move. The per-archetype slices make
   differential information exposure a controlled variable — turning narrated
   biases ("you are sensitive to social hype") into **measured** ones.
4. **Chain memory.** Today each day stands alone. Carrying yesterday's
   stances gives the population state — anchoring, disposition effects, and a
   "what changed since yesterday" delta that means something.
5. **Grounded fractions.** The population and capital shares above are
   reasoned defaults. On-chain wealth-cohort data (supply by balance bands,
   entity-adjusted) can turn them into measured, slowly-refreshed quantities
   — the population becomes an observation, not an assumption.

Each step is scored the same way everything here is scored: against what the
market actually did, on an append-only record, published either way.

## Database

Five tables, two shapes:

| Table | Shape | Contents |
| :--- | :--- | :--- |
| `prices` | per-day upsert | OHLCV + change% + intraday volatility |
| `sentiments` | per-day upsert | 5 scores + source text + analyst explanation |
| `daily_newspapers` | per-day upsert | digest (6 nullable sections) + queries (audit) + raw payload |
| `simulation_runs` | **append-only** (UUID PK) | the daily verdict + pressure + herding + full payload |
| `vector_databases` | pgvector | semantic retrieval (available, not in the main path) |

Inputs are upserts; verdicts are append-only — a published verdict is never
rewritten, and the evaluator keeps the latest run per day. All public tables
run with Row Level Security enabled (no policies — the HTTP API surface is
closed; the app connects as the table owner).

## Usage

```bash
# one-time
pip install -r requirements.txt
python -m alembic upgrade head        # schema at 20260815_0008

# daily flow (the cron runs this: paper → simulation → persist)
python scripts/daily_run.py --skip-if-exists

# pieces, by hand
python main.py newspaper --symbol BTCUSDT          # ~$0.08; reading is $0
python main.py simulation --symbol BTCUSDT         # 9 LLM calls, ~$0.035
python main.py evaluate --symbol BTCUSDT           # $0 — verdicts vs realized closes
python main.py weekly-report --narrative           # $0 digest + 1 narrative call
python main.py customer-report --symbol BTCUSDT --language en
python main.py metrics --symbol BTCUSDT            # $0 stylized-facts statistics

# app ($0 to browse; spends are confirm-gated)
streamlit run app/Home.py
```

Runs key-free for prices (`PRICE_PROVIDER_ORDER=yfinance,ccxt`); the search
and LLM keys live in `.env` (`OPENAI_API_KEY`, `TAVILY_API_KEY`,
`GROQ_API_KEY`, `PERPLEXITY_API_KEY`, `XAI_API_KEY`,
`SUPABASE_CONNECTION_STRING`). Cost: **~$0.12/day per symbol**.

## Honesty rules (kept from day one — they are why the audit was possible)

1. `simulation_runs` is append-only; re-running a day adds a row, never
   rewrites one.
2. No backfill: news searches have no published-before filter, so a backdated
   run would leak hindsight. Gaps stay gaps.
3. Statistics are nullable, never invented — an unmeasured value is `null`
   plus a disclosed warning, not a fabricated neutral.
4. A hit rate never appears without its denominator and its exclusions.
5. Agents never raise — a failed agent degrades to a disclosed fallback.
6. Prompts live only in `ai/prompts/`; model names only in `AI_SETTINGS`.

## Why v1 failed — the post-mortem paper

> 📄 **[When Six Agents Always Have an Opinion: an Honest Negative Result from
> an LLM-Based Behavioral Market Simulation](https://github.com/kozanakyel/kzai-finance/blob/main/docs/paper/kzai-v1-postmortem-v1.0.pdf)**
> — Uğur Akyel, KZAI Finance, report v1.0, 2026-08-15.
> PDF: [`docs/paper/kzai-v1-postmortem-v1.0.pdf`](docs/paper/kzai-v1-postmortem-v1.0.pdf)

**What the numbers said.** Over the 31-run observation window
(2026-07-13 → 08-13) the directional verdict scored **23.3%** at one day
against **56.7%** for an always-NEUTRAL baseline — worse than doing nothing.
None of 21 signal-to-forward-return correlations were significant, and
confidence was *anti*-calibrated: **0 of 16** calls with stated confidence
above 0.2 were correct.

**Why it failed — the structural diagnosis.** Three causes, in order of
weight:

1. **LLM agents always have an opinion.** Asked what they think, six
   personalities always answer, so aggregation manufactures conviction out of
   a flat tape. The weighted vote had no structural "no signal" branch, and
   most days of a real market *are* no signal.
2. **The heavy agents were frozen.** The Methodical Investor chose HOLD in
   31 of 31 runs and the Whale — 35% of all price impact — moved once. A
   population whose largest member never acts cannot transmit information;
   the "crowd" was effectively four small cohorts.
3. **The bolt-ons carried nothing.** XGBoost, the numeric population engine,
   and the GA calibration each failed on their own terms and were removed
   rather than tuned.

**What actually worked.** The measurement apparatus. Append-only persistence
before outcomes existed, nullable-never-invented statistics, and hit rates
that always print their denominator are what made the failure visible in 25
days instead of after years of narrative — which is the paper's argument for
publishing the negative result at all.

The underlying data and methodology are in
[the audit](docs/notes/2026-08-14-reality-audit.md); the removal decisions and
the per-note evaluation are in
[docs/notes/2026-08-13-report-notes-evaluation.md](docs/notes/2026-08-13-report-notes-evaluation.md).

The stored record restarted 2026-08-15 under the clean schema, and the
development line in **Toward a more realistic simulation** above is the
answer to that audit.

## Testing

```bash
python -m pytest                # free tier: $0, offline, deterministic
python -m pytest --run-db       # + real Supabase
python -m pytest --run-net      # + free external APIs
python -m pytest --run-cost     # + paid LLM calls
```

---

*For informational purposes only. Not financial advice.*
