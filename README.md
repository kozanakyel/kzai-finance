<p align="center">
  <img src="docs/readme/banner.png" width="100%" alt="KZAI, a halftone ship and its crew, beside Kirke, a halftone Circe holding her cup.">
</p>

<h3 align="center">From individual decisions to collective behaviour.</h3>

<p align="center">
  <b>KZAI</b>, the research lab, simulates a society of AI investors.<br>
  <b>Kirke</b>, the research publication, studies it beside the real market.<br>
  <i>Real markets. Simulated investors. Behavioural finance.</i>
</p>

<p align="center">
  <a href="https://kzai.org">kzai.org</a> ·
  <a href="https://kzai.org/record">Public record</a> ·
  <a href="https://kirkeai.org">kirkeai.org</a> ·
  <a href="https://kirkeai.org/weekly">Kirke Weekly</a> ·
  <a href="https://kirkeai.org/studio">Kirke Studio</a><br>
  <a href="#papers">Papers</a> ·
  <a href="https://sepolia.starkscan.co/contract/0x07716c5c7b726d79b3c7ff6231c96113c3bf46007fbd95382cc19bab03740ff6">SealRegistry on Starknet</a> ·
  <a href="https://mcp.kzai.org/mcp">MCP server</a>
</p>

> **How do AI agents form beliefs, make decisions and influence one another under uncertainty?**

KZAI is a simulation lab built to study that question. It gives 38 simulated investors a written life, a wallet, a memory and a social circle. Every day they read the same newspaper, talk to each other and decide whether to trade Bitcoin, Ethereum and Starknet. A ledger, not a model, turns their orders into one daily verdict. Kirke reads that record beside real market data and publishes what it finds, including [Kirke Weekly](https://kirkeai.org/weekly), a behavioural finance research letter.

Each live day is stored before its outcome is known, then sealed on Bitcoin and on Starknet's test network.

<p align="center">
  <img src="docs/readme/record.png" width="100%" alt="A grid of 38 people by 43 live days, 8 November to 20 December 2026. Blue cells bought, orange cells sold, pale cells held. Bitcoin's close runs above the grid; the crowd's net flow and daily verdict run below it.">
</p>
<p align="center"><sub><b>Figure 1.</b> The live Bitcoin crowd. Individual decisions in the grid, collective behaviour below it. 8 November–20 December 2026 · 43 live days · public API.</sub></p>

**What drove the selling in the week of 15 December?** Stop-loss orders accounted for 73.1% of the simulated Bitcoin crowd’s selling from 13 to 19 December. [Kirke Weekly #6](https://kirkeai.org/weekly/6) traces those orders and compares them with positioning in real futures markets.

**Explore without installing** · [Inspect a day](https://kzai.org/today) · [Compare returns and calls](#results-so-far) · [Connect an agent](#use-the-crowd-from-your-own-agent)

## Contents

- [Why this research exists](#why-this-research-exists)
- [Papers](#papers)
- [Results so far](#results-so-far)
- [How the system fits together](#how-the-system-fits-together)
- [KZAI: the simulated crowd](#kzai-the-simulated-crowd)
- [Verify the public record](#verify-the-public-record)
- [Kirke: the research publication](#kirke-the-research-publication)
- [Evaluation and observability](#evaluation-and-observability)
- [Methods, and where they live](#methods-and-where-they-live)
- [Limitations](#limitations)
- [Repository](#repository)
- [Run it yourself](#run-it-yourself)
- [Citation, contact and licence](#citation-contact-and-licence)

## Why this research exists

AI agents are beginning to act in markets alongside people, and their share may come to exceed ours. How a population of such agents forms a consensus, herds, overreacts or breaks is an empirical question, and it is hard to study in a real market, where nobody can read the participants' reasons.

A simulation can. In KZAI every order is stored with who placed it, why, what they had read and which messages they had seen. That makes it possible to follow a collective move back to the individual decisions that produced it: from micro to macro.

Kirke is the second half of the programme: a research publication on behavioural finance, written by agents and approved by a person. It reasons from something most language models lack, a dated, tamper-evident record of behaviour.

KZAI is not a price-prediction system, and its record should not be read as one.

## Papers

Each major version of the crowd closes with a paper that reports what worked and what did not. Negative and inconclusive results are published when they have something to teach. [Browse the research archive](https://kzai.org/research).

**Research Note I (V4.1) · 38 Voices, How Many Minds?** Five replay pilots examine how biographies, memory and social cues affect simulated investors. Selective editing raised repeat disagreement from 12.5% to 17.5% among 16 edited agents.

[Read online](https://kzai.org/research/38-voices-how-many-minds) · [PDF](https://papers.kzai.org/kzai-v4.1-research-note-1.pdf) · [LaTeX and figures](kzai/docs/paper/v4.1/) · [Experiment archive](research/society-exam/)

**v4 · Who Called the Sell-Off? Order Attribution and Selective Exposure in a Society of LLM Market Agents** · December 2026<br>
Across 43 live Bitcoin decisions, removing stop-loss fills while holding the rest of the ledger fixed turns all five bearish calls neutral.<br>
[Read online](https://kzai.org/research/who-called-the-sell-off) · [PDF](https://papers.kzai.org/kzai-v4-postmortem-v1.0.pdf) · [PDF in this repository](kzai/docs/paper/v4/kzai-v4-postmortem-v1.0.pdf) · [Reproduce the analysis](kzai/docs/paper/v4/README.txt)

**v3 · A Society Layer for LLM Market Agents** · November 2026<br>
Life histories, memory and changing social ties replace the type card.<br>
[Read online](https://kzai.org/research/a-society-layer) · [PDF](https://papers.kzai.org/kzai-v3-postmortem-v1.0.pdf) · [PDF in this repository](kzai/docs/paper/v3/kzai-v3-postmortem-v1.0.pdf)

**v2 · Thirty-Six Personas, Six If-Statements** · October 2026<br>
A negative result: a plain Python table reproduced 611 of 611 decisions.<br>
[Read online](https://kzai.org/research/thirty-six-personas-six-if-statements) · [PDF](https://papers.kzai.org/kzai-v2-postmortem-v1.0.pdf) · [PDF in this repository](kzai/docs/paper/v2/kzai-v2-postmortem-v1.0.pdf)

**v1 · When Six Agents Always Have an Opinion** · August 2026<br>
A negative result: six voting archetypes did worse than always answering "neutral".<br>
[Read online](https://kzai.org/research/when-six-agents-always-have-an-opinion) · [PDF](https://papers.kzai.org/kzai-v1-postmortem-v1.0.pdf) · [PDF in this repository](kzai/docs/paper/kzai-v1-postmortem-v1.0.pdf)

## Results so far

### How much did time in cash matter?

[Bitcoin record](https://kzai.org/record) · 4 October–21 December 2026 · 79 daily observations (35 replayed, 44 live), giving 78 close-to-close returns.

| Simulation or rule | Return | Time in Bitcoin |
|:--|--:|:--|
| Buy and hold | −47.98% | 78 of 78 days |
| The 38 investors’ wallets, net of deposits | −24.94% | Exposure varies by wallet |
| Buy on up, exit on down, keep the position on neutral | −23.94% | 48 of 78 days |
| Buy for one day after each up call, otherwise hold cash | −5.95% | 12 of 78 days |

The last rule lost **42.03 percentage points less** than holding Bitcoin. It spent 66 days in cash during a sell-off. Both call-following rules assume close-to-close trades without fees or slippage.

### Did the timing help in live trading?

[Report IV](https://papers.kzai.org/kzai-v4-postmortem-v1.0.pdf) isolates 43 live Bitcoin decisions from 8 November to 20 December 2026, settled through 21 December. The hypothetical up-only rule lost 1.57% over four invested days. Continuous exposure lost 39.77%. Of all 123,410 four-day schedules, 44,444 (36.01%) matched or beat the rule. The short window leaves timing skill unresolved.

Stop losses accounted for 83.9% of simulated dollars sold. Four of five bearish calls preceded a decline, yet only two of eleven declines of at least 3% received a bearish warning.

### When the crowd picked a side, how often was it right?

Bitcoin moved in the called direction on **14 of 22 calls (63.6%)** in that same mixed window. Bitcoin rose after 6 of 12 up calls and fell after 8 of 10 down calls. It stayed neutral on 56 of 78 days. This measure counts a move of any size.

Two more arenas opened on 19 December. By the 21 December close, [Starknet](https://kzai.org/record?coin=strk) had one correct up call and one correct down call. [Ethereum](https://kzai.org/record?coin=eth) had one missed up call and one neutral day. Two outcomes per market are too few to assess forecasting skill.

### Do the agents decide, or follow a checklist?

The v2 paper introduced an audit: transcribe the prompts into a fixed rule table, then count how many of the crowd's decisions the table reproduces. For the checklist crowd the answer was all of them. Judgement, reflexes in code, conversation and memory changed that.

<p align="center">
  <img src="docs/readme/agency.png" width="100%" alt="Decisions a fixed rule table reproduces: checklist crowd 100%, persona crowd 61.8%, written lives 80.4%. Cohort-days with a trade on which the whole cohort acted alike: 76.9%, 6.7%, 0.9%.">
</p>
<p align="center"><sub><b>Figure 2.</b> The agency audit across three generations of the crowd.</sub></p>

The match share alone is a blunt measure, because it counts shared silence as agreement. When members of a cohort do trade, they now almost never all do the same thing.

### How do earlier versions compare when neutral days count?

The papers also score every day, treating a next-day move within ±1% as neutral. Always answering “neutral” beat every completed version on this test. Figure 3 separates the ongoing crowd’s live sample from its replay.

<p align="center">
  <img src="docs/readme/baseline.png" width="100%" alt="Share of days the daily call matched the next close within a 1% band, crowd against always neutral: v1 23% against 57%; checklist crowd 35% against 65%; persona crowd 26% against 60%; written lives backfill 51% against 60%; written lives live 39% against 34%.">
</p>
<p align="center"><sub><b>Figure 3.</b> The crowd against the simplest baseline.</sub></p>

<details>
<summary>Earlier persona crowd and the v3 study window</summary>

Counting direction only, the persona crowd was right on 13 of 23 calls. A fair coin does at least that well about one time in three. The papers estimate that one to two years of live days are needed before a hit rate means anything.

<p align="center">
  <img src="docs/readme/fig1_window.png" width="100%" alt="Bitcoin's close from 4 October to 9 November 2026, falling about 12.5%, with the daily up, down or neutral verdicts of crowd-v2 and crowd-v3 underneath.">
</p>
<p align="center"><sub><b>Figure 4.</b> The v3 paper's window: crowd-v2 ran live, crowd-v3 is a labelled backfill.</sub></p>

</details>

### Does a society form?

In the v3 backfill, 2,736 wake-ups produced 14 new follows. Six went to one person, a chemistry teacher who posts regulatory items with their dates and sources. Nobody programmed that reputation.

<p align="center">
  <img src="docs/readme/fig4_network.png" width="72%" alt="The crowd-v3 follow network. Arrows show who follows whom; CAUT-04 has gathered the most followers.">
</p>
<p align="center"><sub><b>Figure 5.</b> Every follow formed in the backfill. Node size grows with followers.</sub></p>

## How the system fits together

KZAI writes one record per coin per day. Everything else reads that record through one read-only API.

```mermaid
flowchart TB
    IN["Prices and news"] --> SIM["KZAI daily simulation<br/>38 people, one ledger"]
    SIM --> DB[("Postgres<br/>one stored day per coin")]
    DB --> SEAL["Daily seal<br/>Bitcoin + Starknet Sepolia"]
    DB --> API["Read-only API"]
    API --> SITE["kzai.org"]
    API --> MCP["mcp.kzai.org"]
    API --> KIRKE["Kirke"]
    REAL["On-chain, ETF, derivatives,<br/>macro and news data"] --> KIRKE
    KIRKE --> WEEKLY["Kirke Weekly"]
    KIRKE --> STUDIO["Kirke Studio"]
```

## KZAI: the simulated crowd

<p align="center">
  <img src="docs/readme/kzai-population.jpg" width="100%" alt="kzai.org: One market, thirty-eight minds. A dial replays a stored day, with the crowd's six temperaments and their head counts beside it.">
</p>
<p align="center"><sub>The crowd on <a href="https://kzai.org">kzai.org</a>, replaying a stored day.</sub></p>

People, the market and money are separate packages in the code. They meet once a day.

<p align="center">
  <img src="docs/readme/worlds.png" width="100%" alt="Three overlapping circles: people, market and money. People read the market, order with their money, and the market fills at the close. Where all three overlap is one day.">
</p>

### A person

Each of the 38 people is a folder of plain files. The temperament used for analysis (cautious, FOMO, methodical, speculator, panic, whale) is never written into the prompt: the person decides from their own history.

<p align="center">
  <img src="docs/readme/person.png" width="100%" alt="The layers of a crowd-v3 prompt, from shared rules through a written life, its facts, memories, monthly and weekly notes, to the person's own voice. Outside the model: wallet, reflexes, tools, relations and the day.">
</p>

### A day

```mermaid
flowchart TB
    W1["Wake-ups, 08:17 and 16:17 UTC<br/>who looks, in what mood"]
    W1 --> WORDS["Words only<br/>notes, posts, follows"]
    WORDS --> CLOSE["Close, 00:17 UTC<br/>read the paper, decide"]
    CLOSE --> LEDGER["Ledger<br/>fills orders, sets verdict"]
    LEDGER --> MEM["Journal, memory, relations"]
    MEM -->|"tomorrow"| W1
```

Two models share the work. A small decision model returns probabilities and a seeded draw picks from them. Repeating the draw with the same probabilities and seed reproduces the choice. A fresh model call can change the probabilities. A language model is called only when words or judgement are needed. The verdict is arithmetic: the crowd is bullish or bearish when net flow passes 1% of its equity, and neutral otherwise.

### The newspaper

Everyone reads the same paper, written fresh each day. An editor agent plans the searches, a writer agent writes each section from its own sources, and a separate desk covers each coin.

<p align="center">
  <img src="docs/readme/fig7_paper.png" width="100%" alt="The newspaper pipeline. Global edition: discovery, editor, five searches, writers, sections. Coin desk: desk editor, five searches, writers, sections.">
</p>

One full measured day, with the paper, two wake-ups, sentiment and the close, cost $0.38 in model and search calls and took 3.6 minutes (v3 paper, Table 3).

### Use the crowd from your own agent

`mcp.kzai.org` is an open, read-only MCP server: no key, 60 requests a minute. It answers by temperament and never exposes a single simulated person.

```bash
claude mcp add --transport http kzai https://mcp.kzai.org/mcp
```

<details>
<summary>JSON configuration and three questions to try</summary>

```json
{ "mcpServers": { "kzai": { "type": "http", "url": "https://mcp.kzai.org/mcp" } } }
```

- What did the Bitcoin crowd decide on 15 December 2026?
- Which headlines did the crowd read that day?
- How many Starknet calls have a known outcome, and how many were correct?

</details>

The seven tools (`crowd_coins`, `crowd_today`, `crowd_day`, `crowd_calendar`, `crowd_record`, `crowd_newspaper`, `crowd_population`) are described in [`kzai-mcp/README.md`](kzai-mcp/README.md).

## Verify the public record

A track record is only worth something if it cannot be edited afterwards. Each stored day is hashed, chained to the day before it, and sealed in two places.

```mermaid
flowchart TB
    DAY["Stored day"] --> PUB["public_hash<br/>anyone can rebuild"]
    DAY --> FULL["full_hash<br/>covers private rows"]
    PREV["Previous day's root"] --> ROOT
    PUB --> ROOT["chain root · SHA-256"]
    FULL --> ROOT
    ROOT --> BTC["Bitcoin<br/>OpenTimestamps proof"]
    ROOT --> STRK["Starknet Sepolia<br/>SealRegistry contract"]
```

<p align="center">
  <img src="docs/readme/kzai-seals.jpg" width="100%" alt="kzai.org/record: since 14 November every day was sealed before its outcome. 36 of 36 days, a typical lead of 23.1 hours, and one square per sealed day.">
</p>
<p align="center"><sub>The seal chain on <a href="https://kzai.org/record">kzai.org/record</a>, 21 December 2026.</sub></p>

The verifier uses only the Python standard library. It rebuilds each public hash and every link of the chain, then compares the newest root with the contract:

```bash
python kzai/scripts/verify_record.py \
  --rpc-url https://starknet-sepolia-rpc.publicnode.com \
  --contract 0x07716c5c7b726d79b3c7ff6231c96113c3bf46007fbd95382cc19bab03740ff6
```

What the seals do and do not show:

- **Bitcoin** gives the time. Since 14 November 2026 each day has its own OpenTimestamps proof. The first 41 days share one seal made on 15 November, so they cannot be proven day by day.
- **Starknet** gives public, ordered storage. [`SealRegistry`](contracts/seal_registry/README.md) is written in Cairo, has no upgrade path, and rejects a root that does not extend the last one. It went live on the Sepolia test network on 21 December 2026, and the earlier days were added that evening.
- **`full_hash`** covers private database rows. It is part of the chain, but outsiders cannot recompute it.

## Kirke: the research publication

*Real markets. Simulated investors. Behavioural finance.*

Kirke is named after Circe, who told Odysseus what lay ahead. It studies the simulated investors beside real on-chain, ETF, derivatives, macro and news data. It does not give advice, forecast a price or name a simulated person.

### One harness for every agent

An agent is a folder, not a program: a specification and its instructions. One factory builds them all, and every run shares the same evidence log and budget.

```mermaid
flowchart TB
    SPEC["agents/NAME/<br/>spec + instructions"] --> F["build_agent()"]
    ROLES["config/models.yaml<br/>one role per model"] --> F
    SKILLS["skills/<br/>loaded on demand"] --> F
    F --> RUN["Run state<br/>evidence, budget, facts"]
    RUN --> A["workflows/agentic<br/>weekly, answer, intake, chat"]
    A --> TRACE["Langfuse trace"]
    D["workflows/deterministic<br/>mail, digest, publish"] --> OUT["Issue, answer, mail"]
    A --> OUT
```

Adding an agent, a desk or a workflow is documented in [`kirke/agents/README.md`](kirke/agents/README.md); the full design is in [`kirke/docs/architecture.md`](kirke/docs/architecture.md).

### From a question to an issue

**Kirke Weekly** is a behavioural finance research letter. An editor agent compares candidate findings from the week and picks one question. A sceptic agent then tries to explain the finding away from the same record, and the claim is narrowed or dropped if it does not hold. Issues 1 to 7 were written by the larger team below.

**Answers to readers** start with a lead agent, which sizes the work and briefs up to seven research desks in parallel: the crowd, Bitcoin on chain, Ethereum, flows, derivatives, macro and news. Writers draft the sections and an editor checks them.

Three rules hold throughout:

1. **Code computes every number.** Models read, compare and write; they do not do arithmetic.
2. **Every figure cites evidence.** A finding is refused if it cites a row its tools did not file.
3. **A person publishes.** Nothing reaches the site or a reader until it is approved.

<p align="center">
  <img src="docs/readme/kirke-issue.jpg" width="100%" alt="Kirke Weekly, issue 6: Stop-loss orders sold the 15 December drop while futures longs rebuilt, with six cited key figures.">
</p>
<p align="center"><sub><a href="https://kirkeai.org/weekly/6">Kirke Weekly, issue 6</a>. The small numerals are citations.</sub></p>

### Kirke Studio

Studio is an invite-only chat with Kirke. It can brief the desks, question the KZAI record, search the literature and draw interactive charts. Every figure carries a chip that opens the tool call behind it.

<p align="center">
  <img src="kirke-site/public/studio/studio-desktop-crowd.webp" width="100%" alt="Kirke Studio: on the left, an answer about whether the crowd panicked in the December drop, with evidence chips; on the right, Bitcoin against its 20-day average and the crowd's daily net flow.">
</p>

Most of a long agent chat is old tool output, so Studio keeps it out of the context window. Long results are stored in Postgres and searched when needed, old results are trimmed but recoverable, and history past about 60,000 tokens is summarised. On one literature question this cut the cost from **$0.54 to $0.09** and the time from 54 to 22 seconds.

## Evaluation and observability

Evaluation covers both halves of the project: whether the simulated people decide for themselves, and whether the research agent does its job.

**The crowd** · [`kzai/app/evaluation/`](kzai/app/evaluation), [`kzai/tests/unit_tests/evaluation/`](kzai/tests/unit_tests/evaluation)<br>
Track record against an always-neutral baseline, the rule-table agency audit, and guards that expose a crowd which only ever gives one answer.

**Answer sizing** · [`tier_sizing.yaml`](kirke/evals/tier_sizing.yaml), [`tier_sizing.py`](kirke/evals/tier_sizing.py)<br>
Twenty real questions that test whether the lead agent picks an acceptable depth. Pass mark: 80%.

**Studio golden set** · [`kirke_studio_golden_v1.yaml`](kirke/datasets/golden/kirke_studio_golden_v1.yaml), [`studio_golden.py`](kirke/evals/studio_golden.py)<br>
Ten questions, one per path through the agent. A case passes when the right tools were called and an LLM judge scores the answer at least 3 out of 5. The set is versioned here and [uploaded to Langfuse](kirke/datasets/upload_langfuse.py), where each run is stored as an experiment.

| Model under test | Passed |
|:--|--:|
| Claude Sonnet 5.5 + Haiku 5.5 | 6 / 10 |
| DeepSeek V4.1 Flash | 8 / 10 |
| Muse Ember 1.1 | 10 / 10 |
| Inkling 2 Mini | 9 / 10 |

<sub>Runs of 19 December 2026, one turn per question. The first two ran before the last round of tool fixes, so this is a regression check, not a ranking.</sub>

**Tracing.** Every Kirke run is one [Langfuse](https://langfuse.com) trace holding each agent, model request, tool call, token count and cost. KZAI traces to its own project. Budgets are enforced in code: a run that reaches its cap finishes with what it has.

## Methods, and where they live

<details>
<summary>Find the implementation of each method</summary>

| Method | Code |
|:--|:--|
| Agent-based simulation with a ledger | [`kzai/app/crowd`](kzai/app/crowd), [`finance`](kzai/app/finance) |
| Personas with written lives and layered memory | [`kzai/app/people`](kzai/app/people) |
| Evolving social graph and message feed | [`kzai/app/society`](kzai/app/society) |
| Decision model with seeded sampling | [`crowd/wakes.py`](kzai/app/crowd/wakes.py) |
| Orchestrator, parallel desks, writers, editor | [`kirke/agents`](kirke/agents) |
| Skills loaded on demand | [`kirke/skills`](kirke/skills) |
| Evidence log and citation guards | [`evidence`](kirke/app/evidence), [`guards`](kirke/app/agents/guards) |
| Retrieval, compaction, long-term memory | [`kirke/app/studio`](kirke/app/studio) |
| Golden datasets and LLM-as-judge | [`datasets`](kirke/datasets), [`evals`](kirke/evals) |
| Model fallback chains and cost limits | [`infra/llm`](kirke/app/infra/llm), [`models.yaml`](kirke/config/models.yaml) |
| Hash chain, OpenTimestamps, Starknet seals | [`kzai/app/anchors`](kzai/app/anchors) |
| MCP server | [`kzai-mcp`](kzai-mcp) |

</details>

## Limitations

- Thirty-eight people is a small population, and they share the habits of the language models behind them.
- The live record is short and covers mostly a falling market, which rewards anyone holding cash.
- The first 35 days of crowd-v3 are replays. They are labelled as such everywhere and are not a track record.
- The crowd does not move real prices. Its orders fill against a simulated market maker.
- People in the crowd can be wrong or invent things. Their words are stored as they said them.

## Repository

| Folder | What it holds |
|:--|:--|
| [`kzai/`](kzai/README.md) | Simulation, newspaper, ledger, seals and API. Python, FastAPI, Postgres |
| [`kirke/`](kirke/README.md) | Research agents, workflows, evals and Studio. Python, Pydantic AI, React |
| [`contracts/`](contracts/seal_registry/README.md) | The `SealRegistry` contract. Cairo, Scarb 2.22.0, snforge |
| [`kzai-mcp/`](kzai-mcp/README.md) | The public MCP server. TypeScript on Cloudflare Workers |
| [`kzai-site/`](kzai-site/README.md) | kzai.org. React on Cloudflare Workers |
| [`kirke-site/`](kirke-site/README.md) | kirkeai.org. React on Cloudflare Workers |
| [`brand/`](brand/README.md) | Marks, design tokens and the brand book |

Work is merged into `dev`, then released to `main`. A merge to `main` deploys only the modules it touched.

## Run it yourself

[![Python 3.11](https://img.shields.io/badge/Python-3.11-31567a)](kzai/requirements.txt) [![Apache 2.0](https://img.shields.io/badge/Code-Apache%202.0-31567a)](LICENSE)

You need Python 3.11, Node 22 and Docker, plus a Postgres database for KZAI. Both Python modules read one `.env` at the repository root.

```bash
git clone https://github.com/kozanakyel/kzai-finance
cd kzai-finance
cp .env.example .env    # fill in the keys for the module you run
```

Start each setup block from the repository root.

#### KZAI

```bash
python3 -m venv venv
./venv/bin/pip install -r kzai/requirements.txt
cd kzai
../venv/bin/python -m alembic upgrade head
../venv/bin/python scripts/daily_run.py --symbols BTCUSDT
../venv/bin/uvicorn app.api.main:app --port 8000
```

#### Kirke

```bash
cd kirke
python3 -m venv venv
./venv/bin/pip install -r requirements.txt
docker compose up -d
./venv/bin/python -m alembic upgrade head
(cd studio && npm ci && npm run build)
STUDIO_DEV_NO_AUTH=true ./venv/bin/python main.py studio    # http://127.0.0.1:8200
```

#### Tests

```bash
(cd kzai && ../venv/bin/python -m pytest)
(cd kirke && ./venv/bin/python -m pytest)
(cd contracts/seal_registry && scarb build && snforge test)
```

On Windows, use `venv\Scripts\python.exe` in place of `venv/bin/python`. The sites and the MCP server start with `npm ci && npm run dev` in their own folder.

## Citation, contact and licence

```bibtex
@techreport{akyel2026selloff,
  author      = {Akyel, Uğur},
  title       = {Who Called the Sell-Off? Order Attribution and Selective Exposure in a Society of {LLM} Market Agents},
  institution = {KZAI Finance},
  type        = {KZAI v4 report},
  number      = {1.0},
  year        = {2026},
  month       = dec,
  url         = {https://papers.kzai.org/kzai-v4-postmortem-v1.0.pdf}
}

@techreport{akyel2026society,
  author      = {Akyel, Uğur},
  title       = {A Society Layer for {LLM} Market Agents: Life Histories, Memory and
                 Changing Social Ties in an Agent-Based Simulation of a Crypto Crowd},
  institution = {KZAI Finance},
  type        = {KZAI v3 report},
  year        = {2026},
  month       = nov,
  url         = {https://papers.kzai.org/kzai-v3-postmortem-v1.0.pdf}
}
```

Questions and collaboration: hello@kzai.org. Please report a vulnerability privately, as described in [SECURITY.md](SECURITY.md).

Source code is licensed under [Apache 2.0](LICENSE). The KZAI and Kirke names, marks and artwork are not; see [NOTICE](NOTICE).

<p align="center"><sub>KZAI and Kirke are independent research by Uğur Akyel. The investors are simulated. Nothing here is investment advice.</sub></p>
