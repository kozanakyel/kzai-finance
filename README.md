# KZAI — Behavioral Market Simulation

> **We don't predict the market. We simulate the people in it.**
>
> Six behavioral investor archetypes read the same day's curated newspaper and
> market context, a simulated market maker and a game theorist interrogate
> their aggregate, and the verdict lands in an append-only log — scored, day
> by day, against what the market then actually did.

**Core = the simulation. Nothing else.** On 2026-08-15 the project was reset
around that sentence: the XGBoost prediction model, the numeric population
engine, the GA calibration, engine versioning, and the standalone news feed
were all removed after a measured audit showed they carried no information.
The full audit — including why the earlier prediction layer failed — is at
[docs/notes/2026-08-14-reality-audit.md](docs/notes/2026-08-14-reality-audit.md),
and the living architecture document with diagrams is
[docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

*No accuracy claims are made in this repository. For informational purposes
only. Not financial advice.*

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
  xAI X); the distilled digest is stored per day and **sliced per archetype**
  — the FOMO trader literally cannot see the macro column. Papers are
  forward-only (a backdated search is hindsight) and cache-first.
- **Sentiment is derived from the newspaper.** The five daily scores
  (politics / fed / trader / bitcoin / overall) are scored from the digest,
  stored in `sentiments`, fed to the personalities, and surfaced in the daily
  and weekly reports and the dashboard.
- **LLMs judge, math aggregates.** The population aggregation
  (`market_impact = capital_share × confidence`, herding measured by headcount
  *and* by capital) and the final weighted vote make zero LLM calls — every
  verdict is reproducible from its stored inputs.
- **Scoring is one question per day.** The simulation said X; the market then
  did Y. No baseline models, no versioning apparatus — hit rates always print
  their denominator, and below 30 scored days every surface says the sample
  is not credible. Statistics are nullable, never invented. Missed days stay
  missed (no backfill — it would leak hindsight).

## The six archetypes

| Archetype | People | Capital | Reads (newspaper sections) |
| :--- | --: | --: | :--- |
| Cautious Investor | 30% | 15% | regulatory · macro · geopolitical |
| FOMO Trader | 25% | 10% | social pulse · market analysis |
| Methodical Investor | 20% | 30% | macro · technical · market analysis |
| Speculator | 15% | 7% | technical · market analysis |
| Panic Seller | 7% | 3% | social pulse · regulatory · geopolitical |
| Whale / Accumulator | 3% | 35% | macro · regulatory |

Population share is **not** capital share — the Whale is one participant in
33 and more than a third of the money, and price impact follows the money.
That asymmetry, and the divergence between headcount herding and
capital-weighted herding, is the core thesis.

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
rewritten, and the evaluator keeps the latest run per day.

## Usage

```bash
# one-time
pip install -r requirements.txt
python -m alembic upgrade head        # schema at 20260815_0007 (the reset)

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

## What was measured, and what was removed

The observation window (2026-07-13 → 08-13) produced a genuine negative
result: the directional verdict scored 23.3% against 56.7% for
"always NEUTRAL", none of the behavioral aggregates correlated with forward
returns, and the confidence signal was inverted (0/16 above 0.2). Two
structural causes were diagnosed — two of six archetypes were near-constant
(including the whale, which carries 35% of impact weight), and the vote had no
real "no signal" branch. The removed components (XGBoost, numeric engine, GA)
each failed on their own terms. Everything is documented, with methodology,
in [the audit](docs/notes/2026-08-14-reality-audit.md); the removal decisions
and the per-note evaluation are in
[docs/notes/2026-08-13-report-notes-evaluation.md](docs/notes/2026-08-13-report-notes-evaluation.md).

The stored record restarted 2026-08-15 under the clean schema. The two
diagnosed defects are the top of the roadmap in
[docs/ARCHITECTURE.md](docs/ARCHITECTURE.md#8-where-this-goes-next-direction-not-commitments).

## Testing

```bash
python -m pytest                # free tier: $0, offline, deterministic
python -m pytest --run-db       # + real Supabase
python -m pytest --run-net      # + free external APIs
python -m pytest --run-cost     # + paid LLM calls
```

---

*For informational purposes only. Not financial advice.*
