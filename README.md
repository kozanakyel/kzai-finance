<p align="center">
  <img src="docs/readme/banner.png" width="100%" alt="KZAI, a halftone ship and its crew, beside Kirke, a halftone Circe holding her cup.">
</p>

<h3 align="center">Kirke is a behavioural-finance research agent. KZAI is the agent-based market simulation it reads.</h3>

<p align="center">
  <b>KZAI</b> models micro-to-macro investor behaviour: 38 named people with wallets, memory and a changing social graph.<br>
  Every stored day is fingerprinted, chained, and sealed on <b>Bitcoin</b> (OpenTimestamps) and <b>Starknet</b> (<code>SealRegistry</code>).<br>
  <b>Kirke</b> reads that crowd beside public market data, writes the weekly letter, and answers in Kirke Studio.
</p>

<p align="center">
  <a href="https://kzai.org">kzai.org</a> ·
  <a href="https://kzai.org/record">Public record &amp; seals</a> ·
  <a href="https://kirkeai.org">kirkeai.org</a> ·
  <a href="https://kirkeai.org/weekly">Kirke Weekly</a> ·
  <a href="https://sepolia.starkscan.co/contract/0x07716c5c7b726d79b3c7ff6231c96113c3bf46007fbd95382cc19bab03740ff6">SealRegistry on Starknet Sepolia</a> ·
  <a href="https://mcp.kzai.org/mcp">MCP</a> ·
  <a href="https://kirkeai.org/studio">Kirke Studio (invite only)</a> ·
  <a href="kzai/docs/paper/v3/kzai-v3-postmortem-v1.0.pdf">v3 postmortem (PDF)</a> ·
  <a href="https://papers.kzai.org/kzai-v3-postmortem-v1.0.pdf">papers.kzai.org</a>
</p>

<table>
  <tr>
    <td align="center"><h2>38</h2>simulated investors,<br>each with a written life</td>
    <td align="center"><h2>3</h2>live coins:<br>Bitcoin, Ethereum, Starknet</td>
    <td align="center"><h2>16</h2>Kirke agents:<br>lead, 7 desks, writers, editor,<br>guards, Studio and its sub-agents</td>
    <td align="center"><h2>$0.14</h2>a crowd day in models<br>(crowd-v3, all 38 people)</td>
    <td align="center"><h2>2 chains</h2>Starknet Sepolia + Bitcoin<br>OpenTimestamps · 42 sealed<br>coin-days on the public record</td>
  </tr>
</table>

This repository is an ongoing empirical research program in behavioural finance and agent-based market simulation. Each major crowd version publishes a postmortem that reports the findings and the misses.

---

## Contents

1. [Research papers and empirical record](#research-papers-and-empirical-record)
2. [System at a glance](#system-at-a-glance)
3. [Dual-chain sealing and verification](#dual-chain-sealing-and-verification)
4. [KZAI: the simulated crowd](#kzai-the-simulated-crowd)
5. [Kirke: the research agent](#kirke-the-research-agent)
6. [Evaluation and observability](#evaluation-and-observability)
7. [What it found, and what it cannot do](#what-it-found-and-what-it-cannot-do)
8. [The repository](#the-repository)
9. [Run it yourself](#run-it-yourself)
10. [Contact, security, licence](#contact-security-licence)

---

## Research papers and empirical record

Every major version of the crowd is closed with a postmortem paper. The papers keep denominators, print the always-neutral baseline, and record what the apparatus failed to show. The PDFs live in this repository and on [papers.kzai.org](https://papers.kzai.org).

| Version | Paper | Window | What it reports |
|---|---|---|---|
| **v3** | [A Society Layer for LLM Market Agents](kzai/docs/paper/v3/kzai-v3-postmortem-v1.0.pdf) · [papers.kzai.org](https://papers.kzai.org/kzai-v3-postmortem-v1.0.pdf) | 4 Oct–8 Nov 2026 | Life histories, memory and changing social ties. crowd-v2 ran 36 live days while Bitcoin fell 12.5%; direction was called on 23 days and was right on 13. |
| **v2** | [Thirty-Six Personas, Six If-Statements](kzai/docs/paper/v2/kzai-v2-postmortem-v1.0.pdf) · [papers.kzai.org](https://papers.kzai.org/kzai-v2-postmortem-v1.0.pdf) | 17 Sep–3 Oct 2026 | A plain transcription of the prompts reproduced 611 of 611 decisions. The models were executing a checklist. |
| **v1** | [When Six Agents Always Have an Opinion](kzai/docs/paper/kzai-v1-postmortem-v1.0.pdf) · [papers.kzai.org](https://papers.kzai.org/kzai-v1-postmortem-v1.0.pdf) | 13 Jul–13 Aug 2026 | Six archetypes finished behind an always-neutral baseline. The measuring apparatus was the part that worked. |

<img src="docs/readme/fig1_window.png" width="100%" alt="Bitcoin's close from 4 October to 9 November 2026, falling about 12.5%, with each crowd's daily call as an up, down or neutral marker underneath.">

<p align="center"><img src="docs/readme/fig3_unanimity.png" width="70%" alt="Bar chart, crowd-v2 vs crowd-v3: cohort-days unanimous 29% vs 47%; acting cohort-days unanimous 7% vs 1%; decisions a rule table reproduces 62% vs 80%."></p>

The public daily record, including hashes and seals, is at [kzai.org/record](https://kzai.org/record). Independent verification is in [Dual-chain sealing and verification](#dual-chain-sealing-and-verification).

---

## System at a glance

KZAI produces one stored day per coin. After the close, that day is fingerprinted and sealed. Everything else reads the stored day through one read-only API.

```mermaid
flowchart TB
    subgraph IN["Inputs, every day"]
        direction LR
        MKT["Binance prices, funding, order book"]
        HEADLINES["daily news from Treg search, 7 + 5 queries"]
    end

    subgraph SIM["KZAI daily ABM simulation"]
        direction LR
        PAPER["the newspaper: global edition + coin desk"]
        PEOPLE["38 people: wakes 08:17 and 16:17 UTC"]
        LEDGER["the ledger: orders, fills, verdict"]
    end

    DB[("Postgres: one stored day per coin")]
    subgraph SEAL["Dual-chain sealing"]
        direction LR
        OTS["Bitcoin OpenTimestamps"]
        REG["Starknet SealRegistry at 01:47 UTC"]
    end
    API["read-only API"]

    subgraph OUT["Readers"]
        direction LR
        SITE["kzai.org"]
        MCP["mcp.kzai.org"]
        KIRKE["Kirke: Weekly, Answers, Studio"]
    end

    MKT --> PAPER
    HEADLINES --> PAPER
    PAPER --> PEOPLE --> LEDGER --> DB
    DB --> OTS
    DB --> REG
    DB --> API
    API --> SITE
    API --> MCP
    API --> KIRKE
    KIRKE --> WEEKLY["Kirke Weekly: kirkeai.org/weekly"]
    KIRKE --> ANSWERS["Answers the owner chooses to send"]
    KIRKE --> STUDIO["Kirke Studio: chat with charts"]
```

| | KZAI | Kirke |
|---|---|---|
| **Question it asks** | What would a crowd of different people do with today's news and today's prices? | What does that crowd's behaviour say, next to on-chain, ETF, derivatives and macro data? |
| **Who works** | 38 personas; a language model is called only when words are needed | a lead agent, 7 research desks, writers, an editor, two guards, and Studio's Kirke with its KZAI and research sub-agents |
| **What comes out** | one verdict per coin per day, every order and every word kept, then a dual-chain seal | a weekly letter, answers to readers, a chat with interactive charts |
| **Where you see it** | [kzai.org](https://kzai.org), [kzai.org/record](https://kzai.org/record), [mcp.kzai.org](https://mcp.kzai.org/mcp) | [kirkeai.org](https://kirkeai.org), [Kirke Weekly](https://kirkeai.org/weekly), [Kirke Studio](https://kirkeai.org/studio) |

---

## Dual-chain sealing and verification

Each stored crowd day is fingerprinted, chained to the day before, timestamped on Bitcoin through OpenTimestamps, and published to the immutable [`SealRegistry`](contracts/seal_registry/README.md) contract on Starknet Sepolia. Bitcoin OpenTimestamps starts as soon as the day is stored. Starknet publication runs at 01:47 UTC (`kzai/deploy/crontab`), after the 00:17 close and the 01:17 retry.

```mermaid
flowchart TB
    DAY["stored crowd day in Postgres"] --> PUB["public_hash of the public run object"]
    DAY --> FULL["full_hash of the private database rows"]
    PUB --> ROOT["SHA-256 chain_root: prev_root, public_hash, full_hash, manifest"]  %% pragma: allowlist secret
    FULL --> ROOT  %% pragma: allowlist secret
    ROOT --> OTS["OpenTimestamps calendars, then a Bitcoin block attestation"]  %% pragma: allowlist secret
    ROOT --> SEAL["SealRegistry.seal on Starknet Sepolia"]  %% pragma: allowlist secret
    SEAL --> ADDR["contract 0x07716c5c7b726d79b3c7ff6231c96113c3bf46007fbd95382cc19bab03740ff6"]
    OTS --> WEB["kzai.org/record"]
    ADDR --> WEB
    WEB --> VER["stdlib verifier: kzai/scripts/verify_record.py"]
```

`public_hash` can be rebuilt from the public API. `full_hash` covers private database rows and is not re-verified publicly. `SealRegistry` is not upgradeable: there is no proxy and no admin path that can rewrite a past seal. Continuity is enforced on every `seal`: genesis requires `prev_root == 0`; later days require `prev_root == head.root` and a strictly greater `day`. <!-- pragma: allowlist secret -->

As of 21 December 2026 the public API lists 42 sealed coin-days (Bitcoin `crowd-v3`: 38 days from 2026-11-13 to 2026-12-20; Ethereum and Starknet: 2 days each). `SealRegistry.head` for all three coins is day `20261220`.

Anyone can rebuild each day's `public_hash` and the SHA-256 chain roots from the public API, print the OpenTimestamps verify command, and optionally compare the tip to the on-chain `SealRegistry` head. The verifier is Python stdlib only: <!-- pragma: allowlist secret -->

```bash
python kzai/scripts/verify_record.py
python kzai/scripts/verify_record.py --symbol BTCUSDT \
  --rpc-url https://starknet-sepolia-rpc.publicnode.com \
  --contract 0x07716c5c7b726d79b3c7ff6231c96113c3bf46007fbd95382cc19bab03740ff6
```

Contract build, tests and addresses: [`contracts/seal_registry/README.md`](contracts/seal_registry/README.md). Explorer: [SealRegistry on Starknet Sepolia](https://sepolia.starkscan.co/contract/0x07716c5c7b726d79b3c7ff6231c96113c3bf46007fbd95382cc19bab03740ff6).

---

## KZAI: the simulated crowd

<p align="center"><img src="docs/readme/kzai-home.jpg" width="100%" alt="The kzai.org home page: From individual decisions to collective behaviour, beside a halftone drawing of a ship and its crew."></p>

KZAI is an agent-based market simulation. Named people with wallets read the day's paper, talk, and place one order each. A ledger fills the orders; no model votes.

```mermaid
flowchart TB
    PERSONA["6-layer persona: shared rules through the person's own voice"]
    PAPER["daily newspaper: global edition plans 7 searches, coin desk plans 5"]
    WAKES["wakes at 08:17 and 16:17 UTC"]
    CROWD["38 heterogeneous investors: wallet, memory, evolving social graph"]
    CLOSE["00:17 UTC close: ledger fills"]
    METRICS["collective crowd metrics and the daily record"]

    PERSONA --> PAPER --> WAKES --> CROWD --> CLOSE --> METRICS
```

### Three worlds, one day

People, the market and money are kept apart in the code. A crowd day is the place where all three meet: people **read** the market, **order** with their money, and the market **fills** at the close. Words never move money on their own.

<img src="docs/readme/worlds.png" width="100%" alt="People, the market and money are three separate domains. Where all three overlap is one crowd day.">

### A person

Each investor is a folder. A written life of 2,255 to 3,336 words, with no type label and no thresholds in the prompt. Around it: a wallet, reflexes written in code (stops, targets, DCA), tools to read the paper and their own history, and memory that fills day by day. The system prompt is assembled as layers, shared rules first and the person's own voice last.

<img src="docs/readme/person.png" width="100%" alt="A person is six prompt layers, from shared rules on the outside to their own voice at the center, and holds a wallet, reflexes, tools and memory.">

### A day

Two wake-ups a day decide who looks. A choice model picks the mood and the action; a language model is called only when the person has something to say. At 00:17 UTC the close fills the orders and the ledger writes the verdict.

<img src="docs/readme/day.png" width="100%" alt="One day runs around a circle: market inputs, wallets, who looks, two rounds of decisions, ledger, evening talk, then store.">

<img src="docs/readme/fig6_day.png" width="100%" alt="The crowd-v3 day: wake-ups at 08:17 and 16:17 UTC, the close at 00:17 UTC, and what carries over to tomorrow.">

### The newspaper

The crowd reads one paper, written fresh each day by agents: a global edition with seven planned searches, and a desk per coin with five more. A coin's paper (global edition plus desk) makes at most 15 searches. Every section is written by its own small model and cites its sources.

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

## Kirke: the research agent

<p align="center"><img src="docs/readme/kirke-home.jpg" width="100%" alt="The kirkeai.org home page: Each week, Bitcoin and its simulated crowd, with the latest issue's buttons and a halftone Kirke medallion."></p>

Kirke is named after Circe, who gave Odysseus the sailing brief past the Sirens. KZAI is the ship's crew; Kirke reads the crew and the sea. Kirke is a behavioural-finance research agent: it never advises, never forecasts a price, and never names one simulated person.

### Shared agent harness

Every Kirke agent is a folder. One factory builds them all. Every run shares one working state, and every run is one Langfuse trace.

```mermaid
flowchart TB
    SPEC["kirke/agents/name: agent.yaml + instructions.md"]
    MODELS["config/models.yaml: one role per model"]
    SKILLS["skills/: loaded whole or on demand"]
    FACTORY["build_agent: Pydantic AI, toolsets, limits, output guards"]
    STATE["shared RunState: evidence log, fact pool, bill"]
    AGENTIC["agentic workflows: 7 desks, weekly, answer, chat, intake"]
    DET["deterministic workflows: daily_mail, digest, publish"]
    OUT["Weekly, CLI, Studio app/studio/turn.py"]
    TRACE["Langfuse trace per run"]

    SPEC --> FACTORY
    MODELS --> FACTORY
    SKILLS --> FACTORY
    FACTORY --> STATE
    STATE --> AGENTIC
    STATE --> DET
    AGENTIC --> OUT
    DET --> OUT
    OUT --> TRACE
```

`app.agents.registry.build_agent(name)` reads the spec, the role and the instructions and returns a ready Pydantic AI `Agent`. Nothing else builds agents. Sixteen agent folders live under `kirke/agents/`.

### The team

Every number in Kirke's writing is computed by code from a tool and cited to an evidence row. Models decide, brief, write and check; they never invent a figure.

```mermaid
flowchart TB
    Q["a question, or Sunday"] --> G{{"Jev guard: is it Kirke's kind of question?"}}
    G --> L["lead agent, Sonnet 5.5: sizes the answer, loads skills, briefs"]
    L --> D1["crowd"]
    L --> D2["Bitcoin on chain"]
    L --> D3["Ethereum"]
    L --> D4["flows and ETFs"]
    L --> D5["derivatives"]
    L --> D6["macro and Fed"]
    L --> D7["news"]
    D1 --> E[("evidence rows: every figure from code")]
    D2 --> E
    D3 --> E
    D4 --> E
    D5 --> E
    D6 --> E
    D7 --> E
    E --> W["writers, Haiku: one section each"]
    W --> ED["editor, Haiku: checks every claim against evidence"]
    ED --> OUT["page, PDF, charts stored in R2"]
```

The lead picks one of five sizes (short answer, short analysis, medium report, long report, weekly issue) and loads only the skills that size needs. A twenty-question evaluation keeps that choice honest (`kirke/evals/tier_sizing.yaml`).

### Kirke Weekly

```mermaid
flowchart LR
    SUN(["Sunday: the worker wakes"]) --> RUN["the team drafts the week that ended"]
    RUN --> R2[("draft in R2")]
    R2 --> MAIL(["the owner gets the preview link"])
    MAIL -->|"publish"| PUB(["kirkeai.org/weekly: issue N + PDF"])
```

Nothing goes out by itself. An issue costs about $0.57 in models. Every night, an hour after KZAI's close, the owner also gets one short mail per coin, computed in code with no model at all.

<p align="center"><img src="docs/readme/kirke-weekly.jpg" width="100%" alt="kirkeai.org/weekly: every issue of the weekly, newest first, each with a headline built from that week's numbers."></p>

### Kirke Studio

Kirke Studio is a web chat with Kirke, a behavioural-finance scientist who can call the seven desks, a KZAI sub-agent and a research sub-agent, and who draws what it finds. It runs in its own container behind Cloudflare Access, at `studio.kirkeai.org`. Access is invite only: [kirkeai.org/studio](https://kirkeai.org/studio).

<p align="center">
  <img src="kirke-site/public/studio/studio-desktop-crowd.webp" width="100%" alt="Kirke Studio on a desktop: the chat on the left answers whether KZAI's crowd panicked in the December drop, with evidence chips; the Charts panel on the right shows Bitcoin against its 20-day average and the crowd's daily net flow.">
</p>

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

#### One turn, end to end

```mermaid
sequenceDiagram
    autonumber
    actor You
    participant Gate as Scope gate (Jev)
    participant Turn as Turn harness
    participant Kirke as Kirke (Sonnet 5.5)
    participant Subs as Desks, KZAI, Research
    participant Mem as Memory
    participant Board as Charts panel

    You->>Gate: a message
    Gate-->>You: off topic? a fixed reply, no model cost
    Gate->>Turn: Kirke's kind of question
    Turn->>Turn: budget mode, model, turn cap $1.50, 6 min
    Turn->>Kirke: memory index + history + today's market line
    Kirke->>Subs: ask_desks, ask_kzai, research (parallel)
    Subs-->>Kirke: findings with evidence rows
    Kirke->>Board: plot, stats, table, vega_chart, html_card
    Kirke-->>You: the answer, streamed, with live activity
    Turn->>Mem: auto memory (Haiku, at most 3 changes)
    Turn->>Turn: compact history past 60K tokens
```

You watch it work: every agent run, model request, tool call and skill load streams to the page as it happens, and each turn is one Langfuse trace. The turn bookkeeping lives in `kirke/app/studio/turn.py`.

#### The harness: keep the context small

Most of a long agent chat's tokens are old tool results. Studio keeps them out, the way a coding agent never pastes a whole repository into its context: it greps, then reads the lines that matter.

```mermaid
flowchart TB
    WEB["a web page, a paper, a 60-day API table"] --> SAVE["research_sources: Postgres + full-text search"]
    SAVE -->|"id + 300-char head"| CTX(["the model's context"])
    SAVE -->|"grep, search, quoted passages (Haiku extractor)"| CTX
    OLD["tool results of earlier turns"] -->|"cut to their first lines + call id"| CTX
    CTX -->|"tool_result(id)"| OLD
    HIST["turns 1 to n-6"] -->|"summary past 60K tokens"| CTX
    LAST["the last 6 turns"] --> CTX
```

| Rule | What it does |
|---|---|
| **Long results out** | a tool result over 4,000 characters is stored as a source; the agent gets an id and a head |
| **Old results short** | tool results of earlier turns are trimmed to their opening lines; `tool_result` brings one back whole |
| **Compaction** | past about 60K tokens, everything but the last six turns is summarised on Haiku. It does not depend on the provider, so it still works after a fallback to DeepSeek |
| **Finish now** | the research agent may only answer once it passes 200K input tokens |

Measured on the same literature question: **$0.54 and 54 s before, $0.09 and 22 s after.**

#### Memory

Modelled on how a coding agent keeps memory: a short index goes into every turn, the rest is found by search when it is needed. The store is Postgres, so memory is backed up with everything else and can be listed, edited and forgotten in the UI.

```mermaid
flowchart TB
    TURN["a finished turn"] --> AUTO["auto memory, Haiku: after the answer, off the hot path"]
    AUTO -->|"add, sharpen, forget: at most 3"| ITEMS[("memory_items: profile, preference, decision, open, finding, hypothesis, fact")]
    SAY["remember this: Kirke's remember tool"] --> ITEMS
    ITEMS -->|"short index"| EVERY(["every turn"])
    ITEMS -->|"memory_search, full text"| ONDEMAND(["when Kirke needs it"])
```

Kirke's own `remember` tool keeps what you say outright. Auto memory keeps what you show without saying it: the frames you like, the charts you ask for, the work left open. A four-turn replay produced three notes for $0.0016.

#### Models, budget and the fallback chain

One line in `kirke/config/models.yaml` moves any role to another model. The month's budget chooses the mode for every turn:

```mermaid
flowchart LR
    N["normal: Sonnet 5.5 + Haiku 5.5, 0-70%"] --> E["eco: Haiku 5.5, 70-95%"]
    E --> DS["after-budget chain, 95-100%"]
    DS --> S["past the budget: the same chain, paid tools off"]
```

When Claude cannot answer (a rate limit, an overload, an outage), or once the budget is spent, Studio walks a chain. The first model that answers wins; a model that fails rests and is skipped.

```mermaid
flowchart LR
    C["Claude: Sonnet, Haiku"] -->|"429, 5xx, timeout, broken tool call, budget"| DS
    subgraph DS["DeepSeek V4.1 Flash"]
        direction TB
        A["DeepSeek API"] --> B["Respan"] --> D["OpenRouter"]
    end
    DS --> F["Muse Ember 1.1: Respan, OpenRouter"] --> I["Inkling 2 Mini: Respan, OpenRouter"]
```

Invited guests get a one-time $5 trial with a $0.50 turn cap: eco first, then a stop. Guests come in through a waitlist on kirkeai.org/studio; the owner approves, and the guest's email is added to the Cloudflare Access list.

#### Charts you can touch, figures you can check

Kirke draws on the Charts panel: line and bar plots, stat cards and tables drawn by the browser, any Vega-Lite chart (scatter, heatmap, candlesticks, brushing and zoom) with its data inline, and small HTML explainers with sliders in a sandboxed frame with no network.

<p align="center"><img src="kirke-site/public/studio/card-cascade.webp" width="70%" alt="An html_card: a liquidation cascade explainer with sliders for average leverage, first drop and book depth, and the resulting price path."></p>

Every figure in an answer carries an evidence chip (`E101`). Click it and you see the tool call and the row it came from.

---

## Evaluation and observability

Agents and models are measured on fixed question sets, then traced in Langfuse. There is no `kzai/evals/` folder and no top-level `datasets/` folder. The evaluation assets that exist:

| Path | Count | What it measures |
|---|---|---|
| [`kirke/evals/tier_sizing.yaml`](kirke/evals/tier_sizing.yaml) | 20 questions, pass score 0.8 | Does the lead pick an acceptable answer size? Run with `python -m evals.tier_sizing` from `kirke/`. The run stops at the first decision, before any tool runs. |
| [`kirke/evals/tier_sizing.py`](kirke/evals/tier_sizing.py) | pydantic-evals dataset + scorer | Loads the YAML, scores the lead's size choice. Also driven by `kirke/tests/test_paid_tiers.py` under `--paid`. |
| [`kirke/datasets/golden/kirke_studio_golden_v1.yaml`](kirke/datasets/golden/kirke_studio_golden_v1.yaml) | 10 Studio questions | One question per Studio path: direct tools, KZAI, desks, web, research, Treg, links. |
| [`kirke/evals/studio_golden.py`](kirke/evals/studio_golden.py) | golden-set runner | Each case is one fresh Studio turn, traced in Langfuse as `studio turn`. Pass: route is 1 and the Haiku judge's quality score is at least 3 out of 5. Cost and sourcing are recorded for information. |
| [`kirke/datasets/upload_langfuse.py`](kirke/datasets/upload_langfuse.py) | uploader | Uploads the golden YAML to Langfuse dataset `kirke-studio-golden-v1`. |
| [`kzai/tests/unit_tests/evaluation/`](kzai/tests/unit_tests/evaluation/) | 5 test modules | Crowd evaluation checks: agency, checklist audit, degeneracy guards, track record, weekly digest. |
| [`kirke/tests/test_evals.py`](kirke/tests/test_evals.py) | free unit test | The tier-sizing dataset loads with 20 cases and known tiers. No model is called. |

Each model was run through the Studio golden set before it joined the fallback chain.

**Langfuse.** Every Kirke run is one Langfuse trace with the run id as its session. Pydantic AI instrumentation sends each agent run, each model request (tokens and cost) and each tool call. Studio turns use session `kirke-studio-<chat>`. `main.py trace <run>` prints the trace's link and what it holds. KZAI traces to its own Langfuse project when keys are set (`KZAI_LANGFUSE_*`); Kirke uses `KIRKE_LANGFUSE_*`. No keys means no tracing. The run's bill (each agent run and each paid data call) is stored on the run and printed by `main.py runs`.

Free tests: `python -m pytest` in `kzai/` or `kirke/`. `--paid` adds model calls, including the twenty-question size evaluation.

---

## What it found, and what it cannot do

KZAI is an experiment about crowds, not a forecaster. The papers report every miss. The figures for the v3 window sit with the papers above.

**From if-statements to people.** In v1 and v2, a Python rule table reproduced 611 of 611 of the crowd's decisions. With judgement, reflexes and talk (crowd-v2), the same table reproduces 61.8%, and when a cohort acts, its members act identically on 6.7% of days instead of 20 of 26. In crowd-v3, whose people hold more often, the table reproduces 80%; the v3 paper takes that apart.

**Direction.** crowd-v2, live for 36 days while Bitcoin fell 12.5%, called direction on 23 days and was right on 13. A crowd that always says "neutral" scores better on the band. We print both.

**Cost.** $0.07 a day for crowd-v2, $0.14 for crowd-v3.

**Limits.** 38 people is a small crowd. The crowd-v3 window is mostly a replay. The crowd never moves a real price; its fills come from a market maker's book in code. LLM personas share one model's habits, and the papers measure how much.

> **Not financial advice.** KZAI's people are simulated. Kirke's letters are research on that simulation beside public market data. Nothing here is a recommendation to buy or sell anything, and there are no accuracy claims.

---

## The repository

One repository. Application modules deploy on their own, and only when their own folder changes on `main`. The Cairo contract is built and tested in `contracts/seal_registry/`; KZAI's jobs publish seals to it.

```mermaid
flowchart TB
    subgraph repo["kzai-finance"]  %% pragma: allowlist secret
        K["kzai/"]
        R["kirke/"]
        KS["kzai-site/"]
        RS["kirke-site/"]
        M["kzai-mcp/"]
        C["contracts/seal_registry/"]
        B["brand/"]
    end
    K -->|"deploy-kzai"| S1["server: kzai-api + kzai-jobs"]
    R -->|"deploy-kirke"| S2["server: kirke-api, kirke-worker, kirke-studio"]
    KS -->|"deploy-kzai-site"| SITE1["Cloudflare: kzai.org"]
    RS -->|"deploy-kirke-site"| SITE2["Cloudflare: kirkeai.org"]
    M -->|"deploy-kzai-mcp"| MCP["Cloudflare: mcp.kzai.org"]
    C --> REG["Starknet Sepolia: SealRegistry"]
    S1 -->|"publish seals at 01:47 UTC"| REG
    S1 -.->|"read-only API"| SITE1
    S1 -.->|"read-only API"| MCP
    S1 -.->|"read-only API"| S2
    S2 -.->|"desk API"| SITE2
```

| Module | What it is | Stack |
|---|---|---|
| [`kzai/`](kzai/README.md) | the crowd: people, newspaper, ledger, nightly run, seals, read-only API | Python 3.11, Pydantic AI, FastAPI, Postgres, Alembic |
| [`kirke/`](kirke/README.md) | the agents: desks, weekly, answers, night mail, Studio | Python 3.11, Pydantic AI, FastAPI, Postgres, R2, Langfuse |
| [`kirke/studio/`](kirke/studio) | Studio's web app | React, Vite, Vega-Lite |
| [`kzai-site/`](kzai-site/README.md) | kzai.org | React, Vite, Cloudflare Worker |
| [`kirke-site/`](kirke-site/README.md) | kirkeai.org | React, Vite, Cloudflare Worker |
| [`kzai-mcp/`](kzai-mcp/README.md) | mcp.kzai.org | TypeScript, MCP server SDK, Cloudflare Worker |
| [`contracts/seal_registry/`](contracts/seal_registry/README.md) | immutable `SealRegistry` | Cairo, Scarb 2.22.0, Starknet Foundry (`snforge`) tests |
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

### Linux and macOS

```bash
git clone https://github.com/kozanakyel/kzai-finance && cd kzai-finance  # pragma: allowlist secret
cp .env.example .env
```

#### KZAI

```bash
python3 -m venv venv && ./venv/bin/pip install -r kzai/requirements.txt
cd kzai && ../venv/bin/python -m alembic upgrade head
../venv/bin/python scripts/daily_run.py --symbols BTCUSDT --no-mail
../venv/bin/uvicorn app.api.main:app --port 8000
```

#### Kirke

```bash
cd ../kirke && python3 -m venv venv && ./venv/bin/pip install -r requirements.txt
docker compose up -d && ./venv/bin/python -m alembic upgrade head
STUDIO_DEV_NO_AUTH=true ./venv/bin/python main.py studio     # http://127.0.0.1:8200
```

### Windows

```powershell
python -m venv venv; .\venv\Scripts\pip install -r kzai\requirements.txt
cd kzai; ..\venv\Scripts\python.exe scripts\daily_run.py --symbols BTCUSDT --no-mail
cd ..\kirke; python -m venv venv; .\venv\Scripts\pip install -r requirements.txt
.\venv\Scripts\python.exe main.py studio
```

The sites and the MCP server: `npm ci && npm run dev` in their folder. The contract: `scarb build` and `snforge test` in `contracts/seal_registry/`. Free tests: `python -m pytest` in `kzai/` or `kirke/`; `--paid` adds model calls.

---

## Contact, security, licence

- **Contact:** hello@kzai.org
- **Security:** please report a vulnerability privately, see [SECURITY.md](SECURITY.md)
- **Licence:** source code is [Apache License 2.0](LICENSE). See [NOTICE](NOTICE) for copyright, brand exclusions (All Rights Reserved: `brand/`, `kzai-site/public/brand/`, `kirke-site/public/brand/`), third-party coin icons, and bundled font licenses.

<p align="center"><sub>KZAI and Kirke are independent research by Uğur Akyel. For informational purposes only. Not financial advice.</sub></p>
