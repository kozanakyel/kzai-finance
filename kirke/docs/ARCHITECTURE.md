# Kirke — Mastra architecture brief

November 4, 2026 · Uğur Akyel

## Purpose

Kirke is an autonomous Mastra agent that researches crypto and gives recommendations tailored to each user's profile. This document is the starting architecture for building the project locally from scratch.

- **In scope:** Mastra (TypeScript), two Postgres databases in Docker, one router and 5 sub-agents, tools, daily-collection and altcoin-detector workflows, prompts read from the database, Anthropic models.
- **Out of scope:** Tiresias, server deployment, payments, exchange trading. Kirke never places trades; it only produces analysis and recommendations.
- **Credentials:** `.env` in the project root is already filled with working keys (see [Available credentials](#available-credentials)). Never print, log or commit their values.
- **KZAI:** Lives in a separate repo with its own database. Kirke reaches it through `api.kzai.org`; if KZAI has no MCP server, the tool calls the read-only REST API directly.

## Overall architecture

```mermaid
flowchart TD
  U["User · Mastra Studio / web chat"] --> K["kirke · router<br/>Sonnet 5.5 · profile card · prompts from DB"]
  K --> M["market<br/>Haiku 5.5"]
  K --> N["new coin<br/>Sonnet 5.5"]
  K --> O["on-chain<br/>Haiku 5.5"]
  K --> S["sentiment<br/>Haiku 5.5"]
  K --> X["macro<br/>Haiku 5.5"]
  M --> T
  N --> T
  O --> T
  S --> T
  X --> T
  subgraph T["Tools"]
    API["Data APIs<br/>Yahoo · Binance · CoinGecko<br/>DexScreener · GeckoTerminal<br/>DefiLlama · GoPlus · RugCheck<br/>FRED · Etherscan · RSS"]
    SCR["Search and scraping<br/>Treg client · Bright Data Web Unlocker"]
    KZ["KZAI<br/>api.kzai.org (read-only)"]
  end
  W["Workflows<br/>daily-collect · alt-detector<br/>deep-research · score-predictions"] --> T
  T --> DB1[("kirke-mastra-pg :5442<br/>conversations · profile card<br/>traces · PgVector")]
  T --> DB2[("kirke-pg :5443<br/>prompts · predictions · lessons<br/>snapshots · candidates")]
```

A user's question flows from the router down to the sub-agents, which share a common tool layer; workflows run the same tools on a schedule, and every record lands in one of two Postgres databases.

## Agents and tools

Kirke is a Mastra supervisor agent. It lists its sub-agents in the `agents` property and decides whom to delegate to by reading each sub-agent's `description` ([Mastra: Supervisor agents](https://mastra.ai/docs/subagents)). Every tool is written with `createTool()`.

| Agent | Job | Tools | Model |
| --- | --- | --- | --- |
| `kirke` (router) | Reads the user profile, delegates, merges results for the user, logs each recommendation to the prediction ledger | `get_user_profile`, `update_user_profile`, `log_prediction`, `render_chart` | `anthropic/claude-sonnet-5-5` |
| `market-agent` | Price, technical indicators (RSI, moving averages), funding rate, open interest | `get_price`, `get_klines`, `get_derivatives`, `calc_indicators` | `anthropic/claude-haiku-5-5` |
| `newcoin-agent` | New listings, contract security, holder distribution, tokenomics | `get_new_listings`, `get_dex_pairs`, `check_token_security`, `get_holders` | `anthropic/claude-sonnet-5-5` |
| `onchain-agent` | TVL, stablecoin flows, protocol revenue | `get_tvl`, `get_stablecoin_flows`, `get_protocol_fees` | `anthropic/claude-haiku-5-5` |
| `sentiment-agent` | News flow, X and Reddit, Fear & Greed index | `get_news`, `get_fear_greed`, `scrape_social`, `web_search` | `anthropic/claude-haiku-5-5` |
| `macro-agent` | US indices, rates, DXY, inflation | `get_yahoo_quote`, `get_fred_series` | `anthropic/claude-haiku-5-5` |

Shared tools (all agents): `web_search` (through Treg: Tavily, Perplexity, Exa, TinyFish), `scrape_page` (Bright Data Web Unlocker; Treg fetch as fallback), `get_kzai_crowd` (KZAI crowd verdict and its historical hit rate).

Two client modules sit under every tool:

- **`treg` client:** one typed wrapper around Treg (`X-Treg-Token`) for all search providers (TinyFish, Keenable, Exa, Tavily, Perplexity), X and page fetch. Tools never call these providers directly.
- **`brightdata` client:** Web Unlocker (zone `BRIGHTDATA_ZONE`) for any page, including ones behind Cloudflare or bot checks, and SERP (zone `BRIGHTDATA_SERP_ZONE`) for search-engine results. This replaces a self-hosted scraper.
- **`browser-use` client:** Browser Use cloud agent for pages that need real interaction (clicks, scrolling, JavaScript-heavy dashboards). Used only when Web Unlocker's fetched page is not enough, since a browser session is slower and costs more.

Rules:

- Calculations (indicators, statistics, scores) are done in code, never by the LLM.
- Every tool output carries its source and a timestamp; answers cite their sources.
- Kirke never issues "buy/sell" orders; it presents a recommendation with a risk note, fitted to the user's profile.

## Data sources

Most data comes from free APIs; scraping is only for pages with no API. Limits and plans change, so check each source's current docs during setup.

| Source | What it gives | Why we chose it | Free-tier limit | Agent |
| --- | --- | --- | --- | --- |
| Yahoo Finance (`yahoo-finance2`) | US indices, DXY, Treasury yields, BTC-USD | No key, broad coverage | Unofficial; sometimes throttles server IPs → cache + FRED fallback | macro, market |
| Binance public API | Candles, symbol list, funding, open interest | Most liquid exchange; diffing the symbol list catches new listings | No key; blocked from US IPs | market, detector |
| CoinGecko Demo | Price, market cap, newly added coins | Thousands of coins in one place | 10,000 calls/month, 100/min; attribution required, no commercial licence | market, new coin |
| DexScreener | New DEX pairs, trending tokens, liquidity | New tokens show up on DEXes before exchanges | No key, per-IP limit | new coin |
| GeckoTerminal | New pools, pool volume | Backup and cross-check for DexScreener | No key, per-IP limit | new coin |
| GoPlus | Contract security, holder distribution | Fastest way to filter honeypots and scam contracts | Basic use needs no key | new coin |
| RugCheck | Solana token risk report | GoPlus equivalent for new Solana tokens | No key | new coin |
| Etherscan V2 | Contract code, transactions, wallets (EVM) | One key, many chains | 5 req/s; Base, BNB, OP, Avalanche may not be on the free plan → Blockscout / GoPlus | new coin, on-chain |
| DefiLlama | TVL, stablecoin flows, protocol revenue | Standard source for DeFi data, open source | No key | on-chain |
| Alternative.me | Fear & Greed index | One-number summary of crowd sentiment | No key | sentiment |
| News RSS | CoinDesk, The Block, Decrypt | Keyless, reliable news flow | None | sentiment |
| FRED | Rates, inflation, money supply, S&P 500, dollar index | US Federal Reserve system; official and free | 120 req/min, no commercial restriction | macro |
| Treg (`treg.to`) | Web and news search (TinyFish, Keenable, Exa, Tavily, Perplexity), page fetch, X | One token for many providers; already used in KZAI | Prepaid balance; TinyFish news search is free | all |
| Bright Data Web Unlocker + SERP | Any web page (proxy, unblocks protected sites), search-engine results | Replaces a self-hosted scraper; already used in KZAI | Paid, credit on the account | all |
| KZAI | Crowd verdict, record, personas | Kirke's own "crowd view" signal | `KZAI_API_KEY` | all |

Kirke does not hit these APIs on every question: `daily-collect` pulls the data into `kirke-pg` and the agents read from there, so free quotas are never exceeded. If Kirke becomes a paid product, CoinGecko Demo must be replaced by a plan that allows commercial use (for example CoinMarketCap Basic). Sources: [CoinMarketCap Academy](https://coinmarketcap.com/academy/it/article/understanding-crypto-api-subscription-models-for-traders-in-2026) · [Costbench: Etherscan](https://www.costbench.com/software/onchain-analytics/etherscan-api/hidden-costs/) · [FreeAPIHub: FRED](https://freeapihub.com/apis/fred-api)

Pages to scrape (Bright Data Web Unlocker first; Treg fetch as fallback):

| Page | Why | Tool |
| --- | --- | --- |
| Binance announcements (new listings, Launchpool, Alpha) | Listings are announced here before they reach the API | Bright Data Web Unlocker |
| Upbit and Coinbase listing announcements | Korean listings often trigger sharp price moves | Bright Data Web Unlocker |
| Token unlock calendars | Upcoming supply pressure | Bright Data Web Unlocker |
| X accounts and search results | Project account age, community momentum, sentiment | Treg (X) · Bright Data |

Note: the Binance API blocks some countries (for example US IPs); no issues are expected from a server in Germany or from Turkey. For market data only, `data-api.binance.vision` can also be used.

## Databases

Two separate Postgres containers run locally; LibSQL is not used anywhere. Mastra's own records and Kirke's application data stay apart. KZAI's database is already separate, and Kirke reaches it only through the API.

| Container | Port | Image | Owner | Contents |
| --- | --- | --- | --- | --- |
| `kirke-mastra-pg` | 5442 | `pgvector/pgvector:pg17` | Mastra | `PostgresStore`: conversation history, working memory (profile card), workflow state, traces and evals · `PgVector`: semantic memory |
| `kirke-pg` | 5443 | `pgvector/pgvector:pg17` | Kirke app | Prompt registry, skill versions, daily data snapshots, prediction ledger, lessons, observation inbox, behaviour signals, altcoin candidates |

`kirke-pg` tables (first version):

| Table | Purpose | Key fields |
| --- | --- | --- |
| `prompts` | Agent instructions, versioned | `agent`, `version`, `body`, `status` (candidate / active / archived), `author`, `created_at` |
| `market_snapshots` | Raw data collected daily | `source`, `symbol`, `as_of`, `payload` (jsonb) |
| `predictions` | Every Kirke recommendation | `user_id`, `asset`, `direction`, `horizon_days`, `confidence`, `reason_tags`, `snapshot_ids`, `created_at` |
| `prediction_scores` | 7- and 30-day outcomes | `prediction_id`, `horizon_days`, `realized_return`, `hit` |
| `lessons` | Lessons drawn from past results | `text`, `evidence_ids`, `sample_size`, `hit_rate`, `status` |
| `observations` | Kirke's own notes (tool errors, user corrections) | `kind`, `detail`, `trace_id` |
| `user_events` | Behaviour signals | `user_id`, `event`, `asset`, `meta` |
| `alt_candidates` | Altcoin-detector findings | `symbol`, `chain`, `source`, `first_seen`, `checks` (jsonb), `score` |

Rules: keep Mastra trace retention short (for example 30 days). Rows in `prompts` are never updated; every change is a new version.

## Prompts and user memory

Agent instructions live in the `kirke-pg.prompts` table, not in code. Each agent reads its active version at run time; in Mastra, `instructions` can be a function ([Mastra: request context](https://mastra.ai/docs/server/request-context)).

```ts
export const kirke = new Agent({
  id: 'kirke',
  model: 'anthropic/claude-sonnet-5-5',
  instructions: async () => getActivePrompt('kirke'), // 5-minute cache
  agents: { marketAgent, newcoinAgent, onchainAgent, sentimentAgent, macroAgent },
  tools: { getUserProfile, updateUserProfile, logPrediction, renderChart },
  memory: kirkeMemory, // PostgresStore + PgVector on kirke-mastra-pg
})
```

- Initial prompts are loaded once from `seed/prompts/*.md`; after that the database is the single source of truth.
- If the table is empty, `getActivePrompt` falls back to the seed file, so an agent is never left without instructions.
- Structured data that goes into a prompt (profile, lesson list) is passed in a compact form (TOON or short `key: value` lines).

User memory has three parts:

1. **Profile card:** Mastra working memory, per user (resource) and schema-based. Fields: `risk` (low / medium / high), `horizon` (active trading / swing / long term), `experience` (beginner / intermediate / expert), `focus` (e.g. new Solana tokens), `style` (short / detailed, technical / plain), `red_lines` (e.g. never suggest leverage). Each field carries a `source` (stated / inferred) and a `confidence`.
2. **Conversation archive:** Search over past conversations with Mastra semantic memory (PgVector).
3. **Behaviour signals:** `kirke-pg.user_events`, summarised nightly and added to the profile card as candidate inferences.

An inference never overwrites something the user stated themselves.

## Workflows and visual output

There are four Mastra workflows; the scheduled ones are triggered by Mastra's scheduler or `node-cron`.

| Workflow | Trigger | What it does |
| --- | --- | --- |
| `daily-collect` | Nightly at 03:00 | Pulls all API sources, writes `market_snapshots`, produces a daily summary |
| `alt-detector` | Hourly | Detects new coins, filters and scores them, hands those above the threshold to `newcoin-agent` |
| `deep-research` | On request ("look into this coin") | Runs the sub-agents in parallel; Kirke merges the results into a report |
| `score-predictions` | Daily | Scores predictions that reached 7 or 30 days against the realised price (code, no LLM) |

`alt-detector` steps:

1. **Detect:** diff of the Binance symbol list against the previous snapshot, Binance / Upbit / Coinbase announcements, new pools on DexScreener and GeckoTerminal, newly added coins on CoinGecko.
2. **Filter (code):** GoPlus / RugCheck security checks, minimum liquidity, volume-to-market-cap ratio, top-10 holder share, upcoming unlocks.
3. **Score:** a 0–100 "stands out" score from the checks, written to `alt_candidates`.
4. **Note:** for candidates above the threshold, `newcoin-agent` writes a short note, which is also logged in `predictions`.

Visual output:

- The `render_chart` tool returns a structured chart spec, not drawing code (type: line / bar / scatter / pie; series; axis labels; source).
- In chat, the frontend renders that spec with a ready-made chart component (tool call → component, via the Vercel AI SDK).
- For X posts and reports, `render_png` turns the same spec into a PNG on the server (for example Vega-Lite → SVG → PNG).
- If the prototype has no frontend yet, inspecting tool output in Mastra Studio and producing files with `render_png` is enough.

## Local setup

A separate `kirke` repo; Node 22+, TypeScript, Mastra.

```text
kirke/
  src/mastra/
    index.ts            # Mastra instance: agents, workflows, storage (kirke-mastra-pg)
    agents/             # kirke.ts + 5 sub-agents
    tools/              # market/ newcoin/ onchain/ sentiment/ macro/ common/
    workflows/          # daily-collect, alt-detector, deep-research, score-predictions
    memory.ts           # PostgresStore + PgVector + working-memory schema
  src/db/               # kirke-pg connection, schema, migrations
  src/prompts/          # getActivePrompt + cache
  seed/prompts/         # initial prompts (*.md)
  docker-compose.yml
  .env.example
```

```yaml
name: kirke
services:
  kirke-mastra-pg:
    container_name: kirke-mastra-pg
    image: pgvector/pgvector:pg17
    environment: { POSTGRES_USER: kirke_mastra, POSTGRES_PASSWORD: kirke_mastra, POSTGRES_DB: kirke_mastra }
    ports: ["127.0.0.1:${KIRKE_MASTRA_PG_PORT:-5442}:5432"]
    volumes: [kirke_mastra_pg:/var/lib/postgresql/data]
  kirke-pg:
    container_name: kirke-pg
    image: pgvector/pgvector:pg17
    environment: { POSTGRES_USER: kirke, POSTGRES_PASSWORD: kirke, POSTGRES_DB: kirke }
    ports: ["127.0.0.1:${KIRKE_PG_PORT:-5443}:5432"]
    volumes: [kirke_pg:/var/lib/postgresql/data]
volumes: { kirke_mastra_pg: {}, kirke_pg: {} }
```

Another project on this machine already runs a container called `mastra-pg` on port 5433. Kirke's containers and volumes are prefixed with `kirke`, and its host ports are 5442 and 5443 (5432, 5433 and Supabase's 54321–54324 are avoided). Both ports are bound to `127.0.0.1`, so the databases are reachable only from this machine. Compose reads the ports from `.env`; if one is ever taken, change `KIRKE_MASTRA_PG_PORT` / `KIRKE_PG_PORT` and the matching database URL.

Environment variables:

| Variable | Required | Note |
| --- | --- | --- |
| `ANTHROPIC_API_KEY` | Yes | Default model provider for all agents |
| `DEEPSEEK_API_KEY` / `OPEN_ROUTER_API_KEY` / `OPENAI_API_KEY` | Filled | Alternative models (cheaper sub-agents, fallbacks, comparisons) |
| `PERPLEXITY_API_KEY` | Filled | Direct Perplexity access when not going through Treg |
| `KIRKE_MASTRA_PG_PORT` / `KIRKE_PG_PORT` | Yes | Host ports for the two containers: 5442 / 5443 |
| `KIRKE_MASTRA_DATABASE_URL` | Yes | `postgresql://kirke_mastra:kirke_mastra@localhost:5442/kirke_mastra` |
| `KIRKE_DATABASE_URL` | Yes | `postgresql://kirke:kirke@localhost:5443/kirke` |
| `KZAI_API_BASE` / `KZAI_API_KEY` | Yes | `https://api.kzai.org` + read-only key |
| `TREG_API_KEY` / `TREG_BASE_URL` | Yes | Search, page fetch and X through Treg (`https://treg.to`) |
| `WEB_UNLOCKER_BRIGHTDATA_API_KEY` / `BRIGHTDATA_ZONE` / `BRIGHTDATA_SERP_ZONE` | Yes | Bright Data Web Unlocker (`kzai_llm`) and SERP (`serp_api3`) zones |
| `BROWSER_USE_API_KEY` | Filled | Browser Use cloud agent for interactive pages |
| `RESEND_API_KEY` | Filled | Email delivery (e.g. a daily digest) |
| `COINGECKO_API_KEY` | Yes | Free Demo key |
| `FRED_API_KEY` | Yes | Free |
| `ETHERSCAN_API_KEY` | Yes | Free, V2 multichain |

Keyless sources: Yahoo Finance, Binance public, DexScreener, GeckoTerminal, DefiLlama, GoPlus, RugCheck, Alternative.me, RSS.

## First task and acceptance criteria

The project starts with this task; the first version is done when every criterion below is met.

> Build a locally running Kirke prototype with the architecture in this brief. Use Mastra and do not use LibSQL; storage is the two Postgres databases in `docker-compose.yml`. First get the skeleton, the database schema, and `kirke` + `market-agent` + `newcoin-agent` working; then add the other agents and the workflows. Read prompts from the database. Every tool gets at least one test. If a key is missing, the tool returns a clear error and the app does not crash.

Acceptance criteria:

- [ ] `docker compose up` starts both Postgres containers; Mastra uses LibSQL nowhere
- [ ] Migrations create the 8 tables in `kirke-pg`; seed prompts load
- [ ] In Mastra Studio, "short-term outlook for BTC" goes from the router to the sub-agents and returns an answer with sources
- [ ] Every recommendation is written to `predictions`
- [ ] Adding a new version to `prompts` and setting it `active` changes agent behaviour without a restart (after the cache expires)
- [ ] Profile card: when the user says "I'm a long-term holder", `horizon` is filled as `stated`
- [ ] Triggering `alt-detector` manually writes scored rows to `alt_candidates`
- [ ] `render_chart` returns a chart spec and `render_png` produces a PNG file
- [ ] A tool with a missing key returns a clear error message

Sources: [Mastra: Storage](https://mastra.ai/docs/memory/storage) · [Mastra: Agents](https://mastra.ai/docs/agents/overview) · [Mastra: Supervisor agents](https://mastra.ai/docs/subagents)

## Available credentials

`.env` already exists in the project root and every key below has a working value with credit or quota on the account. Build real clients for them; do not stub them out.

| Group | Keys |
| --- | --- |
| LLMs | Anthropic, DeepSeek, OpenRouter, OpenAI, Perplexity |
| Search and scraping | Treg, Bright Data Web Unlocker + SERP, Browser Use |
| Data APIs | CoinGecko, FRED, Etherscan |
| KZAI | `KZAI_API_BASE`, `KZAI_API_KEY` (read-only) |
| Email | Resend |

## Git rules

`.env` is already in the folder and holds real keys. So the very first step is `git init` plus a `.gitignore` that ignores `.env`, and `git status` must confirm `.env` is untracked before anything is committed.

- The first commit contains only `.gitignore`, `.env.example`, `README.md` and the empty skeleton.
- `.env` and any file containing a key never enter the repo; no key is written in code, everything is read from `process.env`.
- Commit each time an acceptance criterion is met; the message says what was done.
- A remote repo is optional; if one is created, it is private.

```gitignore
# Secrets
.env
.env.*
!.env.example
.dev.vars

# Dependencies and build output
node_modules/
dist/
.mastra/
coverage/

# Local data and logs
*.log
data/
exports/

# Editor and OS
.vscode/*
!.vscode/extensions.json
.idea/
.DS_Store
```

## .env template

Filled in as `.env` in the project root when the project starts; it never enters the repo (`.gitignore`). The repo keeps only the empty `.env.example`.

```bash
# LLMs
ANTHROPIC_API_KEY=
DEEPSEEK_API_KEY=
OPEN_ROUTER_API_KEY=
OPENAI_API_KEY=
PERPLEXITY_API_KEY=

# Databases (docker-compose reads the ports from here)
KIRKE_MASTRA_PG_PORT=5442
KIRKE_PG_PORT=5443
KIRKE_MASTRA_DATABASE_URL=postgresql://kirke_mastra:kirke_mastra@localhost:5442/kirke_mastra
KIRKE_DATABASE_URL=postgresql://kirke:kirke@localhost:5443/kirke

# KZAI (read-only)
KZAI_API_BASE=https://api.kzai.org
KZAI_API_KEY=

# Search, page fetch and X (Treg gateway)
TREG_API_KEY=
TREG_BASE_URL=https://treg.to

# Scraping (Bright Data Web Unlocker + SERP)
WEB_UNLOCKER_BRIGHTDATA_API_KEY=
BRIGHTDATA_ZONE=kzai_llm
BRIGHTDATA_SERP_ZONE=serp_api3

# Browser automation (interactive pages)
BROWSER_USE_API_KEY=

# Email
RESEND_API_KEY=

# Data APIs (free keys)
COINGECKO_API_KEY=
FRED_API_KEY=
ETHERSCAN_API_KEY=
```
