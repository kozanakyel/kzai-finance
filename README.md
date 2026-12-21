<p align="center">
  <img src="docs/readme/banner.png" width="100%" alt="KZAI, a halftone ship and its crew, beside Kirke, a halftone Circe holding her cup.">
</p>

<h3 align="center">We don't predict the market. We simulate the people in it, and then we read them.</h3>

<p align="center">
  <b>KZAI</b> is a crowd of 38 LLM investors who read the day's paper, talk, and place one order each.<br>
  <b>Kirke</b> is a team of research agents that reads that crowd beside real market data, writes a weekly letter, and talks with you in Kirke Studio.
</p>

<p align="center">
  <a href="https://kzai.org">kzai.org</a> ·
  <a href="https://kirkeai.org">kirkeai.org</a> ·
  <a href="https://kirkeai.org/weekly">Kirke Weekly</a> ·
  <a href="https://mcp.kzai.org/mcp">mcp.kzai.org</a> ·
  <a href="https://kirkeai.org/studio">Kirke Studio (invite only)</a> ·
  <a href="kzai/docs/paper/v3/kzai-v3-postmortem-v1.0.pdf">Paper</a>
</p>

<p align="center">
  <img src="kirke-site/public/studio/studio-desktop-crowd.webp" width="100%" alt="Kirke Studio on a desktop: the chat on the left answers whether KZAI's crowd panicked in the December drop, with evidence chips; the Charts panel on the right shows Bitcoin against its 20-day average and the crowd's daily net flow.">
</p>

<table>
  <tr>
    <td align="center"><h2>38</h2>simulated investors,<br>each with a written life</td>
    <td align="center"><h2>3</h2>live coins:<br>Bitcoin, Ethereum, Starknet</td>
    <td align="center"><h2>16</h2>Kirke agents:<br>lead, 7 desks, writers, editor,<br>guards, Studio and its sub-agents</td>
    <td align="center"><h2>$0.14</h2>a crowd day in models<br>(crowd-v3, all 38 people)</td>
  </tr>
</table>

---

## Contents

1. [How the two fit together](#how-the-two-fit-together)
2. [KZAI: the simulated crowd](#kzai-the-simulated-crowd)
3. [Kirke: the research agents](#kirke-the-research-agents)
4. [Kirke Studio: an agent harness you can watch](#kirke-studio-an-agent-harness-you-can-watch)
5. [What it found, and what it cannot do](#what-it-found-and-what-it-cannot-do)
6. [The repository](#the-repository)
7. [Run it yourself](#run-it-yourself)
8. [Papers](#papers)
9. [Contact, security, licence](#contact-security-licence)

---

## How the two fit together

KZAI produces one stored day per coin. Everything else reads that day through one read-only API.

```mermaid
flowchart TB
    subgraph IN[" Inputs, every day "]
        direction LR
        MKT["Binance prices<br/>funding · order book"]
        NEWS["the day's news<br/>Treg search · 7 + 5 queries"]
    end

    subgraph KZAI[" KZAI · the crowd "]
        direction LR
        PAPER["the newspaper<br/>global edition + coin desk"]
        PEOPLE["38 people<br/>wake-ups 08:00 · 16:00 UTC"]
        LEDGER["the ledger<br/>orders → fills → verdict"]
    end

    DB[("Postgres<br/>one row per person per day")]
    API["api.kzai.org<br/>read-only"]

    subgraph OUT[" Readers "]
        direction LR
        SITE["kzai.org<br/>today · record · population"]
        MCP["mcp.kzai.org<br/>open MCP server"]
        KIRKE["Kirke<br/>desks · weekly · Studio"]
    end

    MKT --> PAPER
    NEWS --> PAPER
    PAPER --> PEOPLE --> LEDGER --> DB --> API
    API --> SITE
    API --> MCP
    API --> KIRKE
    KIRKE --> WEEKLY["Kirke Weekly<br/>kirkeai.org/weekly"]
    KIRKE --> STUDIO["Kirke Studio<br/>chat with charts"]
```

| | KZAI | Kirke |
|---|---|---|
| **Question it asks** | What would a crowd of different people do with today's news and today's prices? | What does that crowd's behaviour say, next to on-chain, ETF, derivatives and macro data? |
| **Who works** | 38 personas, one LLM call only when words are needed | a lead agent, 7 research desks, writers, an editor, two guards, and Studio's Kirke with its KZAI and research sub-agents |
| **What comes out** | one verdict per coin per day, every order and every word kept | a weekly letter, answers to readers, a chat with interactive charts |
| **Where you see it** | [kzai.org](https://kzai.org), [mcp.kzai.org](https://mcp.kzai.org/mcp) | [kirkeai.org](https://kirkeai.org), Kirke Studio |

---

## KZAI: the simulated crowd

<p align="center"><img src="docs/readme/kzai-home.jpg" width="100%" alt="The kzai.org home page: From individual decisions to collective behaviour, beside a halftone drawing of a ship and its crew."></p>

### Three worlds, one day

People, the market and money are kept apart in the code. A crowd day is the place where all three meet: people **read** the market, **order** with their money, and the market **fills** at the close. Words never move money on their own.

<img src="docs/readme/worlds.png" width="100%" alt="People, the market and money are three separate domains. Where all three overlap is one crowd day.">

### A person

Each investor is a folder. A written life of 2,255 to 3,336 words, with no type label and no thresholds in the prompt. Around it: a wallet, reflexes written in code (stops, targets, DCA), tools to read the paper and their own history, and memory that fills day by day.

<img src="docs/readme/person.png" width="100%" alt="A person is six prompt layers, from shared rules on the outside to their own voice at the center, and holds a wallet, reflexes, tools and memory.">

### A day

Two wake-ups a day decide who looks. A choice model picks the mood and the action; a language model is called only when the person has something to say. At 00:17 UTC the close fills the orders and the ledger writes the verdict.

<img src="docs/readme/day.png" width="100%" alt="One day runs around a circle: market inputs, wallets, who looks, two rounds of decisions, ledger, evening talk, then store.">

<img src="docs/readme/fig6_day.png" width="100%" alt="The crowd-v3 day: wake-ups at 08:00 and 16:00 UTC, the close at 00:17 UTC, and what carries over to tomorrow.">

### The newspaper

The crowd reads one paper, written fresh each day by agents: a global edition with seven planned searches, and a desk per coin with five more. Every section is written by its own small model and cites its sources.

<img src="docs/readme/fig7_paper.png" width="100%" alt="The newspaper pipeline: discovery, editor, five searches, writers and sections for the global edition, then a desk editor and a coin desk per coin.">

### The crowd changes its own ties

People follow and unfollow each other. The relations ledger is real state, kept across days. This is the follow graph after the first weeks of crowd-v3:

<p align="center"><img src="docs/readme/fig4_network.png" width="70%" alt="The crowd-v3 follow network: personas such as CAUT-04 and WHALE-01 gather followers; arrows show who follows whom."></p>

### Use the crowd from your own agent

`mcp.kzai.org` is an open, read-only MCP server over the KZAI API: no key, 60 requests a minute. It answers by temperament and never exposes one simulated person. Add it to any MCP client:

```bash
claude mcp add --transport http kzai https://mcp.kzai.org/mcp
```

```json
{ "mcpServers": { "kzai": { "type": "http", "url": "https://mcp.kzai.org/mcp" } } }
```

| Tool | Returns |
|---|---|
| `crowd_coins` | the three arenas (Bitcoin, Ethereum, Starknet) and each one's newest day |
| `crowd_today` | the newest stored day: the verdict, said against did, flows and orders by temperament |
| `crowd_day` | any stored day, plus how its call turned out at the next close |
| `crowd_calendar` | which days exist, with their verdicts |
| `crowd_record` | the scorecard: every call and its outcome, money against holding the coin |
| `crowd_newspaper` | the paper the crowd read that day |
| `crowd_population` | who the crowd is, by temperament: head counts, subtypes, simulated money |

<p align="center"><img src="docs/readme/kzai-today.jpg" width="100%" alt="kzai.org/today: one day of the crowd, with what they said and what they did as two bars, the verdict, the net flow and the stored day picker."></p>

---

## Kirke: the research agents

<p align="center"><img src="docs/readme/kirke-home.jpg" width="100%" alt="The kirkeai.org home page: Each week, Bitcoin and its simulated crowd, with the latest issue's buttons and a halftone Kirke medallion."></p>

Kirke is named after Circe, who gave Odysseus the sailing brief past the Sirens. KZAI is the ship's crew; Kirke reads the crew and the sea.

### The team

Every number in Kirke's writing is computed by code from a tool and cited to an evidence row. Models decide, brief, write and check; they never invent a figure.

```mermaid
flowchart TB
    Q["a question, or Sunday"] --> G{{"Jev guard<br/>is it Kirke's kind of question?"}}
    G --> L["lead agent · Sonnet 5.5<br/>sizes the answer · loads skills · briefs"]
    L --> D1["crowd"]
    L --> D2["Bitcoin on chain"]
    L --> D3["Ethereum"]
    L --> D4["flows · ETFs"]
    L --> D5["derivatives"]
    L --> D6["macro · Fed"]
    L --> D7["news"]
    D1 & D2 & D3 & D4 & D5 & D6 & D7 --> E[("evidence rows<br/>every figure from code")]
    E --> W["writers · Haiku<br/>one section each"]
    W --> ED["editor · Haiku<br/>checks every claim against evidence"]
    ED --> OUT["page · PDF · charts<br/>stored in R2"]
```

The lead picks one of five sizes (short answer, short analysis, medium report, long report, weekly issue) and loads only the skills that size needs. A twenty-question evaluation keeps that choice honest (`kirke/evals/tier_sizing.yaml`).

### Kirke Weekly

```mermaid
flowchart LR
    SUN(["Sunday<br/>the worker wakes"]) --> RUN["the team drafts<br/>the week that ended"]
    RUN --> R2[("draft in R2")]
    R2 --> MAIL(["the owner gets<br/>the preview link"])
    MAIL -->|"publish"| PUB(["kirkeai.org/weekly<br/>issue N + PDF"])
```

Nothing goes out by itself. An issue costs about $0.57 in models. Every night, an hour after KZAI's close, the owner also gets one short mail per coin, computed in code with no model at all.

<p align="center"><img src="docs/readme/kirke-weekly.jpg" width="100%" alt="kirkeai.org/weekly: every issue of the weekly, newest first, each with a headline built from that week's numbers."></p>

---

## Kirke Studio: an agent harness you can watch

Kirke Studio is a web chat with Kirke, a behavioural-finance scientist who can call the seven desks, a KZAI sub-agent and a research sub-agent, and who draws what it finds. It runs in its own container behind Cloudflare Access, at `studio.kirkeai.org`.

<table>
  <tr>
    <td width="50%"><img src="kirke-site/public/studio/studio-phone-chat.webp" alt="Studio on a phone: the answer, with the tools it used, two chart links and evidence chips E101 to E103 in the text."></td>
    <td width="50%"><img src="kirke-site/public/studio/studio-phone-charts.webp" alt="Studio's Charts tab on a phone: Bitcoin vs its 20-day average with KZAI's crowd net flow, and three key numbers."></td>
  </tr>
  <tr>
    <td align="center"><sub>The chat: what it used, links to its charts, an evidence chip after every figure.</sub></td>
    <td align="center"><sub>The Charts tab: every chart stays, pinned or hidden, per chat.</sub></td>
  </tr>
</table>

### One turn, end to end

```mermaid
sequenceDiagram
    autonumber
    actor You
    participant Gate as Scope gate (Jev)
    participant Turn as Turn harness
    participant Kirke as Kirke (Sonnet 5.5)
    participant Subs as Desks · KZAI · Research
    participant Mem as Memory
    participant Board as Charts panel

    You->>Gate: a message
    Gate-->>You: off topic? a fixed reply, no model cost
    Gate->>Turn: Kirke's kind of question
    Turn->>Turn: budget mode → model · turn cap $1.50 · 6 min
    Turn->>Kirke: memory index + history + today's market line
    Kirke->>Subs: ask_desks · ask_kzai · research (parallel)
    Subs-->>Kirke: findings with evidence rows
    Kirke->>Board: plot · stats · table · vega_chart · html_card
    Kirke-->>You: the answer, streamed, with live activity
    Turn->>Mem: auto memory (Haiku, at most 3 changes)
    Turn->>Turn: compact history past 60K tokens
```

You watch it work: every agent run, model request, tool call and skill load streams to the page as it happens, and each turn is one Langfuse trace.

### The harness: keep the context small

Most of a long agent chat's tokens are old tool results. Studio keeps them out, the way a coding agent never pastes a whole repository into its context: it greps, then reads the lines that matter.

```mermaid
flowchart TB
    WEB["a web page · a paper<br/>a 60-day API table"] --> SAVE["research_sources<br/>Postgres + full-text search"]
    SAVE -->|"id + 300-char head"| CTX(["the model's context"])
    SAVE -->|"grep · search · quoted passages<br/>(Haiku extractor)"| CTX
    OLD["tool results of earlier turns"] -->|"cut to their first lines<br/>+ call id"| CTX
    CTX -->|"tool_result(id)"| OLD
    HIST["turns 1 … n−6"] -->|"summary past 60K tokens"| CTX
    LAST["the last 6 turns"] --> CTX
```

| Rule | What it does |
|---|---|
| **Long results out** | a tool result over 4,000 characters is stored as a source; the agent gets an id and a head |
| **Old results short** | tool results of earlier turns are trimmed to their opening lines; `tool_result` brings one back whole |
| **Compaction** | past about 60K tokens, everything but the last six turns is summarised on Haiku. It does not depend on the provider, so it still works after a fallback to DeepSeek |
| **Finish now** | the research agent may only answer once it passes 200K input tokens |

Measured on the same literature question: **$0.54 and 54 s before, $0.09 and 22 s after.**

### Memory

Modelled on how a coding agent keeps memory: a short index goes into every turn, the rest is found by search when it is needed. The store is Postgres, so memory is backed up with everything else and can be listed, edited and forgotten in the UI.

```mermaid
flowchart TB
    TURN["a finished turn"] --> AUTO["auto memory · Haiku<br/>after the answer, off the hot path"]
    AUTO -->|"add · sharpen · forget<br/>at most 3"| ITEMS[("memory_items<br/>profile · preference · decision<br/>open · finding · hypothesis · fact")]
    SAY["'remember this'<br/>Kirke's remember tool"] --> ITEMS
    ITEMS -->|"short index"| EVERY(["every turn"])
    ITEMS -->|"memory_search · full text"| ONDEMAND(["when Kirke needs it"])
```

Kirke's own `remember` tool keeps what you say outright. Auto memory keeps what you show without saying it: the frames you like, the charts you ask for, the work left open. A four-turn replay produced three notes for $0.0016.

### Models, budget and the fallback chain

One line in `kirke/config/models.yaml` moves any role to another model. The month's budget chooses the mode for every turn:

```mermaid
flowchart LR
    N["normal<br/>Sonnet 5.5 + Haiku 5.5<br/>0–70%"] --> E["eco<br/>Haiku 5.5<br/>70–95%"]
    E --> DS["after-budget chain<br/>95–100%"]
    DS --> S["past the budget<br/>the same chain, paid tools off"]
```

When Claude cannot answer (a rate limit, an overload, an outage), or once the budget is spent, Studio walks a chain. The first model that answers wins; a model that fails rests and is skipped.

```mermaid
flowchart LR
    C["Claude<br/>Sonnet · Haiku"] -->|"429 · 5xx · timeout<br/>broken tool call · budget"| DS
    subgraph DS[" DeepSeek V4.1 Flash "]
        direction TB
        A["DeepSeek API"] --> B["Respan"] --> D["OpenRouter"]
    end
    DS --> F["Muse Ember 1.1<br/>Respan · OpenRouter"] --> I["Inkling 2 Mini<br/>Respan · OpenRouter"]
```

Invited guests get a one-time $5 trial with a $0.50 turn cap: eco first, then a stop. Guests come in through a waitlist on kirkeai.org/studio; the owner approves, and the guest's email is added to the Cloudflare Access list.

### Charts you can touch, figures you can check

Kirke draws on the Charts panel: line and bar plots, stat cards and tables drawn by the browser, any Vega-Lite chart (scatter, heatmap, candlesticks, brushing and zoom) with its data inline, and small HTML explainers with sliders in a sandboxed frame with no network.

<p align="center"><img src="kirke-site/public/studio/card-cascade.webp" width="70%" alt="An html_card: a liquidation cascade explainer with sliders for average leverage, first drop and book depth, and the resulting price path."></p>

Every figure in an answer carries an evidence chip (`E101`). Click it and you see the tool call and the row it came from.

### Evaluated, not vibed

| Evaluation | What it checks |
|---|---|
| `evals/tier_sizing` | 20 questions: does the lead pick the right answer size? |
| `evals/studio_golden` | a 10-question golden set in Langfuse: right route, right sources, and a judge's quality score of at least 3 out of 5 |

Each model was run through the golden set before it joined the fallback chain.

---

## What it found, and what it cannot do

KZAI is an experiment about crowds, not a forecaster. The papers report every miss.

<img src="docs/readme/fig1_window.png" width="100%" alt="Bitcoin's close from 4 October to 9 November 2026, falling about 12.5%, with each crowd's daily call as an up, down or neutral marker underneath.">

<p align="center"><img src="docs/readme/fig3_unanimity.png" width="70%" alt="Bar chart, crowd-v2 vs crowd-v3: cohort-days unanimous 29% vs 47%; acting cohort-days unanimous 7% vs 1%; decisions a rule table reproduces 62% vs 80%."></p>

**From if-statements to people.** In v1 and v2, a Python rule table reproduced 611 of 611 of the crowd's decisions. With judgement, reflexes and talk (crowd-v2), the same table reproduces 61.8%, and when a cohort acts, its members act identically on 6.7% of days instead of 20 of 26. In crowd-v3, whose people hold more often, the table reproduces 80%; the v3 paper takes that apart.

**Direction.** crowd-v2, live for 36 days while Bitcoin fell 12.5%, called direction on 23 days and was right on 13. A crowd that always says "neutral" scores better on the band. We print both.

**Cost.** $0.07 a day for crowd-v2, $0.14 for crowd-v3.

**Limits.** 38 people is a small crowd. The crowd-v3 window is mostly a replay. The crowd never moves a real price; its fills come from a market maker's book in code. LLM personas share one model's habits, and the papers measure how much.

> **Not financial advice.** KZAI's people are simulated. Kirke's letters are research on that simulation beside public market data. Nothing here is a recommendation to buy or sell anything, and there are no accuracy claims.

---

## The repository

One repository, five modules side by side. Each deploys on its own, and only when its own folder changes on `main`.

```mermaid
flowchart LR
    subgraph repo[kzai-finance]
        K[kzai/]
        R[kirke/]
        KS[kzai-site/]
        RS[kirke-site/]
        M[kzai-mcp/]
        B[brand/]
    end
    K -->|deploy-kzai| S1[(server · kzai-api + kzai-jobs)]
    R -->|deploy-kirke| S2[(server · kirke-api · kirke-worker · kirke-studio)]
    KS -->|deploy-kzai-site| C1[Cloudflare · kzai.org]
    RS -->|deploy-kirke-site| C2[Cloudflare · kirkeai.org]
    M -->|deploy-kzai-mcp| C3[Cloudflare · mcp.kzai.org]
    S1 -. read-only API .-> C1
    S1 -. read-only API .-> C3
    S1 -. read-only API .-> S2
    S2 -. desk API .-> C2
```

| Module | What it is | Stack |
|---|---|---|
| [`kzai/`](kzai/README.md) | the crowd: people, newspaper, ledger, nightly run, read-only API | Python 3.11, Pydantic AI, FastAPI, Postgres, Alembic |
| [`kirke/`](kirke/README.md) | the agents: desks, weekly, answers, night mail, Studio | Python 3.11, Pydantic AI, FastAPI, Postgres, R2, Langfuse |
| [`kirke/studio/`](kirke/studio) | Studio's web app | React, Vite, Vega-Lite |
| [`kzai-site/`](kzai-site/README.md) | kzai.org | React, Vite, Cloudflare Worker |
| [`kirke-site/`](kirke-site/README.md) | kirkeai.org | React, Vite, Cloudflare Worker |
| [`kzai-mcp/`](kzai-mcp/README.md) | mcp.kzai.org | TypeScript, MCP server SDK, Cloudflare Worker |
| [`brand/`](brand/README.md) | logos, tokens, the brand book and the script that builds every asset | SVG, Python |

### Deploys and secrets

Work goes `dev` → pull request → `main`; a merge to `main` deploys only the folders it touched (`.github/workflows/deploy-<module>.yml`). Every deploy can also be started by hand from the Actions tab. The KZAI and Kirke deploys run their own migrations before they restart, and wait until `/health` answers with the new commit.

```
.env           local values, for runs on this computer      (never committed)
.env.prod      server values                                 (never committed)
.env.example   the same names with no values                 (committed)
```

`.env.prod` lives in GitHub as one Actions secret, `PROD_ENV`. To change a key: edit the line in `.env.prod`, paste the whole file into `PROD_ENV`, and run the deploy of the module that uses it. KZAI and Kirke get everything above the `DEPLOY-ONLY` line; the sites and the MCP server take only their own keys; the lines under `DEPLOY-ONLY` stay in GitHub and never reach the server. Each Python module keeps its own database and `alembic/`; their migrations never meet.

---

## Run it yourself

Each module reads one `.env` at the repo root. Copy `.env.example` and fill what the module you run needs. <!-- pragma: allowlist secret -->

<details open>
<summary><b>Linux and macOS</b></summary>

```bash
git clone https://github.com/kozanakyel/kzai-finance && cd kzai-finance
cp .env.example .env

# KZAI
python3 -m venv venv && ./venv/bin/pip install -r kzai/requirements.txt
cd kzai && ../venv/bin/python -m alembic upgrade head
../venv/bin/python scripts/daily_run.py --symbols BTCUSDT --no-mail
../venv/bin/uvicorn app.api.main:app --port 8000

# Kirke
cd ../kirke && python3 -m venv venv && ./venv/bin/pip install -r requirements.txt
docker compose up -d && ./venv/bin/python -m alembic upgrade head
STUDIO_DEV_NO_AUTH=true ./venv/bin/python main.py studio     # http://127.0.0.1:8200
```
</details>

<details>
<summary><b>Windows</b></summary>

```powershell
python -m venv venv; .\venv\Scripts\pip install -r kzai\requirements.txt
cd kzai; ..\venv\Scripts\python.exe scripts\daily_run.py --symbols BTCUSDT --no-mail
cd ..\kirke; python -m venv venv; .\venv\Scripts\pip install -r requirements.txt
.\venv\Scripts\python.exe main.py studio
```
</details>

The sites and the MCP server: `npm ci && npm run dev` in their folder. Free tests: `python -m pytest` in `kzai/` or `kirke/`; `--paid` adds model calls.

---

## Verify the public record

Anyone can rebuild each day's `public_hash` and the SHA-256 chain digests from the
public API, print the OpenTimestamps verify command, and optionally compare the tip
to the on-chain `SealRegistry` head. The verifier is **Python stdlib only** (no
`starknet-py`):

```bash
python kzai/scripts/verify_record.py
python kzai/scripts/verify_record.py --symbol BTCUSDT \
  --rpc-url https://starknet-sepolia-rpc.publicnode.com \
  --contract 0x07716c5c7b726d79b3c7ff6231c96113c3bf46007fbd95382cc19bab03740ff6
```

`full_hash` covers private database rows and is not public. Contract details:
[`contracts/seal_registry/README.md`](contracts/seal_registry/README.md).

## Papers

| | |
|---|---|
| **v3** · [A Society Layer for LLM Market Agents](kzai/docs/paper/v3/kzai-v3-postmortem-v1.0.pdf) | life histories, memory and changing social ties |
| **v2** · [Thirty-Six Personas, Six If-Statements](kzai/docs/paper/v2/kzai-v2-postmortem-v1.0.pdf) | why a checklist crowd is a rule table |
| **v1** · [When Six Agents Always Have an Opinion](kzai/docs/paper/kzai-v1-postmortem-v1.0.pdf) | the first crowd and its post-mortem |

---

## Contact, security, licence

- **Contact:** hello@kzai.org
- **Security:** please report a vulnerability privately, see [SECURITY.md](SECURITY.md)
- **Licence:** source code is [Apache License 2.0](LICENSE). See [NOTICE](NOTICE) for copyright, brand exclusions (All Rights Reserved: `brand/`, `kzai-site/public/brand/`, `kirke-site/public/brand/`), third-party coin icons, and bundled font licenses.

<p align="center"><sub>KZAI and Kirke are independent research by Uğur Akyel. For informational purposes only. Not financial advice.</sub></p>
