# Kirke's architecture

Kirke is a behavioural finance research publication: *Real markets. Simulated investors. Behavioural finance.*
It studies real market data beside KZAI's society of simulated investors.

Kirke Weekly, its research letter, is written by an editor agent and tested by a sceptic agent
(`agents/letter`, `agents/sceptic`). This page describes the larger desk team, which answers readers'
questions and writes the classic form of the weekly:
one main agent decides and edits, seven research desks read the data, section writers write, an
editor checks. Code does everything that must not depend on a model: the arithmetic, the charts,
the page, the PDF, storage and mail.

Two kinds of work reach the agents:

- **The weekly issue.** Every Sunday the worker drafts the issue for the Sunday-to-Saturday week
  that just ended. The owner reads the draft and says "publish"; only then does it appear on
  kirkeai.org/weekly.
- **An answer to a question.** Readers leave questions on the site; they are stored, read by the
  Jev guard, acknowledged, and listed for the owner once a day. Nothing is answered by itself.
  When the owner picks one, the agents answer it; the owner reads the draft and says "send".

## Layers

```mermaid
flowchart TB
  subgraph T["1 · Triggers · plain code"]
    T1["the Sunday schedule<br/>(worker, once a week)"]
    T2["the site form → Jev guard<br/>→ acknowledgement → the owner's daily list"]
    T3["the owner's command<br/>main.py answer N · weekly · publish · send"]
  end
  subgraph L["2 · The main agent · Sonnet 5.5"]
    L1["assesses, sizes the answer, briefs,<br/>reads, edits; writes only the short parts"]
  end
  subgraph S["3 · Skills · loaded on demand"]
    S1["sizes: short-answer · short-analysis ·<br/>report · weekly-issue"]
    S2["craft: kzai-crowd · research-craft · charts"]
    S3["output: documents · mail"]
  end
  subgraph D["4 · Sub-agents · all Haiku 5.5"]
    D1["7 desks: crowd · bitcoin_chain · ethereum ·<br/>flows · derivatives · macro · news"]
    D2["section writers · the editor"]
  end
  subgraph X["5 · Tools and sources · plain code; code computes every number"]
    X1["KZAI · Binance · OKX · Bybit · CoinMetrics · mempool.space ·<br/>Etherscan · DefiLlama · bitcoin-data.com · Coinbase ·<br/>FRED · Yahoo · ForexFactory · Treg · Bright Data · RSS"]
    X2["arithmetic · draw_chart"]
  end
  subgraph O["6 · Output · plain code"]
    O1["page and PDF"]
    O2["R2 (kirke-reports), written over the S3 API;<br/>the site Worker only reads it"]
    O3["mail: the owner's preview;<br/>the asker only on 'send'"]
  end
  T --> L
  L -->|load_capability / assess| S
  L -->|ask_desks, write_sections, edit| D
  D --> X
  L --> O1 --> O2
  O1 --> O3
```

| Folder | What lives there |
|---|---|
| `agents/` | **every agent is a folder**: `agent.yaml` (role, output, tools, skills, guards, limits) and `instructions.md`. `lead`, `chat`, `writer`, `editor`, `guard`, `desks/<desk>`. How to add one: `agents/README.md` |
| `config/models.yaml` | **every model is a role**: lead, desk, writer, editor, guard, chat; max tokens, effort, caching; the fallback |
| `skills/` | the nine skills (`SKILL.md`), loaded whole (inline) or on demand (deferred) as each spec says |
| `app/agents` | `registry.build_agent(name)` builds any agent from its spec; `spec.py`, `prompts.py`, `skills.py`; per agent the run code (`lead/run.py`, `desks/run.py`, `writing/`), its tools (`lead/tools.py`, `chat/tools.py`), its output checks (`guards/`) and the code that writes its briefs (`briefs/`) |
| `app/workflows` | **every workflow is a package with a `flow.py`**. `agentic/` (a model decides): `weekly`, `answer`, `intake`, `chat`; `deterministic/` (plain code, no model): `daily_mail`, `digest`, `publish`. `SCHEDULE` in `__init__.py` is what the worker runs every round |
| `app/runtime` | `RunState`: the working state every agent of a run shares (evidence, bill, fact pool, sections) |
| `app/conversation` | the owner's chats (`store.py`) and what Kirke was told to remember (`memory.py`) |
| `app/playground` | `Agent.to_web` around any agent, on 127.0.0.1 only |
| `app/api` | kirke-api: the form's endpoint, unsubscribe, health. No model keys, no chat |
| `app/intake` | questions: stored, read by the Jev guard, acknowledged |
| `app/tools` | the agents' tools: one toolset per desk, the shared market tools, `draw_chart` |
| `app/sources` | one module per source: fetch, compute, return a `Datum`; made once per run, cached across runs |
| `app/charts` | the chart catalogue: each kind's loader and drawing, the brand theme |
| `app/documents` | the page, the PDF, the mails, storing drafts and publishing issues |
| `app/evidence` | every datum a run used, as a row cited `[E12]` in the text |
| `app/kzai`, `app/crowd` | KZAI's read-only API (temperaments only, never one person) and the crowd arithmetic. Fetching uses `KZAI_API_BASE`; a citation a reader can open is `kzai_public_url` on `KZAI_PUBLIC_SITE` (`https://kzai.org`) |
| `app/infra` | database, models and prices, Langfuse tracing, HTTP, Treg, mail, R2 |
| `evals/` | pydantic-evals datasets (YAML) and their scorers: `python -m evals.tier_sizing` |

## The main agent

The main agent is not the writer. It reads the job, decides how big the answer must be, loads
the skills that size needs, briefs the desks in parallel, reads their typed findings (never raw
tables), writes the thesis and the outline, has the writers write, has the editor check, and
returns the piece. Its instructions are `agents/lead/instructions.md`; its tools, skills and limits are in `agents/lead/agent.yaml`.

```mermaid
flowchart TD
  IN["a job: the weekly issue, or a question the owner chose"] --> A["1 · assess<br/>scope · shape · window · data needed ·<br/>advice or forecast · the owner's words"]
  A --> TIER{"2 · the size"}
  TIER -->|one fact, one number| K["short answer"]
  TIER -->|one question, 2-3 angles| KA["short analysis"]
  TIER -->|several desks| R["medium report"]
  TIER -->|a deep look| U["long report"]
  TIER -->|Sunday| H["weekly issue"]
  K & KA & R & U & H --> SK["assess loads the skills from code"]
  SK --> PAR["3 · ask_desks: complete briefs, in parallel"]
  PAR --> RD["4 · read the findings; at most one more round"]
  RD --> OUT["5 · thesis and outline; write_sections in parallel<br/>(reports and the weekly)"]
  OUT --> CHK["6 · edit, then rewrite_section where needed"]
  CHK --> RET["7 · return the piece; the output check<br/>holds every citation and chart to the run"]
```

### Sizes

| Size | When | Desks | Tool calls per desk | Who writes | Length | Output |
|---|---|---|---|---|---|---|
| short answer | one fact, one number, a definition | 0-1 | 3 | the main agent | up to 150 words | mail text |
| short analysis | one question from 2-3 angles | 2-3 | 5 | the main agent | 300-700 words | page, at most 1 chart |
| medium report | a topic that needs several desks | 3-5 | 8 | outline by the main agent; 3-6 sections by writers | 1,500-2,500 | page, 3-6 charts, PDF |
| long report | a deep look from many angles | 5-7 | 10 | outline and thesis by the main agent; 6-10 sections | 3,000-6,000 | page, charts, PDF |
| weekly issue | Sunday, or the owner's word | all 7 | 10 | outline, thesis, opening by the main agent; sections by writers | 1,800-3,000 | page, 10-14 charts, PDF |

The numbers live in `app/agents/lead/types.py` (`TIER_RULES`) and are enforced by the tools: a desk
round past the size's desks is refused, a desk's tool calls are capped, writers exist only for
reports and the weekly. A question asking for advice is answered as a mirror (what the record
shows people did in similar moments and what happened to them); a price forecast becomes "what
does the crowd expect, and how did its expectations turn out". Kirke never advises, never
forecasts a price, never names one simulated person.

### Tools of the main agent

| Tool | Opened by | What it does |
|---|---|---|
| `assess` | always | records the size and why; loads the size's skills from code |
| `ask_desks` | always | runs desks in parallel on complete briefs; their findings join the fact pool |
| `draw_chart` | the charts skill | draws a catalogue chart from the run's data, stores it in R2, files its rows |
| `write_sections` | the writing bundle | Haiku writers write the sections in parallel from the fact pool |
| `rewrite_section` | the writing bundle | one section again, with notes |
| `edit` | the writing bundle | the editor checks the whole draft against the fact pool |
| `prepare_mail` | the mail skill | the subject and a note for the asker's mail; it never sends |
| `load_capability` | the framework | loads a skill the main agent wants beyond what assess loaded |

### Skills

Each `skills/<name>/SKILL.md` is a PydanticAI capability with `defer_loading=True`: the main agent
sees only its name and one-line description until it is loaded; then its instructions arrive and
its tools open (`app/agents/skills.py`). Which agent gets which skill, and how, is in its `agent.yaml`: `skills` (deferred) or `inline_skills` (whole, in the instructions).

| Skill | Loaded when | Holds |
|---|---|---|
| `short-answer` | size short answer | 3-6 sentences, figure with date and comparison, the mirror frame |
| `short-analysis` | size short analysis | which desks, the page's shape, the one-chart rule |
| `report` | medium and long reports | outlining, section briefs, the bull/bear round, editing |
| `weekly-issue` | the weekly | what every issue covers, the two halves in balance, the steps |
| `kzai-crowd` | the crowd is involved | reading the record, live and replay days, the language |
| `research-craft` | every piece | the writing rules |
| `charts` | sizes with charts | every chart kind: what it shows, when to use it, its title and reading line |
| `documents` | every piece | what each field of the piece means and how it renders |
| `mail` | a short answer | who gets which mail and when |

The writers receive `research-craft` and `charts` in their instructions; the crowd desk receives
`kzai-crowd`.

## The desks, the writers, the editor

All on Haiku 5.5. A desk sees only its brief (objective, questions, window, boundaries, a tool-call
limit), never the reader's question. It reads raw data with its own tools and returns a
`DeskReport`: a reading, findings with figure, comparison, date and evidence ids, chart ideas,
gaps. Its output check refuses a finding that cites an evidence id its tools did not file.

| Desk | Domain | Sources |
|---|---|---|
| crowd | KZAI's simulated crowd: verdicts, said vs did, flows by temperament, standing orders vs choices, similar days, the scorecard | KZAI API |
| bitcoin_chain | cost basis, MVRV, exchange flows and balance, activity, mining | CoinMetrics, mempool.space, bitcoin-data.com |
| ethereum | dollar liquidity on Ethereum, bitcoin bridged to Ethereum, gas, ETH/BTC | Etherscan, DefiLlama, Binance |
| flows | spot ETF flows, IBIT holdings, the Coinbase premium, stablecoin supply | bitcoin-data.com, Treg, Coinbase, Binance, DefiLlama |
| derivatives | funding, open interest, long/short, taker ratio, options, liquidations | Binance futures, OKX, Bybit |
| macro | rates, the dollar, equities, gold, the calendar | FRED, Yahoo, ForexFactory |
| news | headlines, dated articles, X, Reddit, search interest, Fear and Greed | RSS, Treg, Bright Data, Alternative.me |

Every desk also holds the shared market tools (price, candles, indicators; Binance, then Yahoo,
then Treg). The writers share one fact pool, the thesis and the whole outline, so no writer prints
a figure its neighbour printed differently; each sets its own heading and may draw two charts.
The editor never rewrites: it returns problems with fixes, and the main agent decides.

## Numbers, evidence, charts

- Every request to an outside site (bitcoin-data.com, Binance, CoinMetrics, DefiLlama, OKX, Bybit,
  Gate.io, Coinbase, mempool.space, news sites) goes through Bright Data's Web Unlocker, locally and on
  the server, so no per-IP limit or block lands on Kirke's address (`app/infra/http.py`). Services
  called with Kirke's own keys (Etherscan, FRED, CoinGecko, KZAI, Treg) are called directly, so the
  keys never pass through a third party.
- A source (`app/sources`) fetches and computes; a model never does arithmetic. Every call returns
  a `Datum` and is made once per run (a chart draws exactly what its desk read); public data is
  kept in `source_cache` across runs for its TTL.
- A tool files each datum as an evidence row; the text cites it as `[E12]`. The page turns the
  citations into a numbered sources list. A figure without a citation is not printed.
- `draw_chart` is the only way a chart is made: from the run's data, by the kind's drawing code,
  into R2 at `runs/{id}/charts/{chart}.svg|png`. Titles and reading lines are the writers'. The
  catalogue is in `app/charts/kinds.py`; the `charts` skill describes each kind.

## A run, end to end

```mermaid
sequenceDiagram
  autonumber
  participant W as worker / owner's command
  participant R as app/workflows
  participant L as main agent · Sonnet
  participant D as desks · Haiku
  participant Y as writers · Haiku
  participant E as editor · Haiku
  participant S as R2
  participant O as the owner
  W->>R: weekly (Sunday) or answer N
  R->>R: runs row, KZAI days up to date, the run's state
  R->>L: the job (the week and last issue's watch list, or the question with Jev's reading)
  L->>L: assess: the size; its skills load
  L->>D: ask_desks: briefs in parallel
  D-->>L: DeskReports (findings with evidence ids)
  L->>Y: write_sections: thesis, outline, fact pool
  Y->>S: draw_chart: runs/{id}/charts
  Y-->>L: sections with their own headings
  L->>E: edit
  E-->>L: problems and fixes
  L-->>R: the piece (checked: citations, charts, sections, size)
  R->>R: the page; the PDF for reports and the weekly
  R->>S: weekly/drafts/{secret} or answers/{code}/{secret}, and runs/{id}/ record
  R->>O: mail: the preview link, the PDF, cost, notes
  O->>R: "publish" / "send" (main.py publish N / send N)
  R->>S: weekly/{n} and weekly/index.json, or the asker's mail
```

## Files in R2

| Key | What | Who sees it |
|---|---|---|
| `weekly/index.json` | the published issues | everyone (the site reads it) |
| `weekly/{n}/index.html`, `report.pdf` | issue n | everyone, at kirkeai.org/weekly/{n} |
| `weekly/drafts/{secret}/...` | a weekly draft waiting for the owner | whoever has the link (unlisted, noindex) |
| `answers/{code}/{secret}/...` | the answer to one question | the owner, then the asker once sent |
| `runs/{id}/evidence.json`, `findings.json`, `cost.json`, `publication.json`, `charts/` | the run's record | nobody publicly; Kirke only |

There is no local folder: the server keeps no files, and tests use a memory store.

## Tracing

Every run is one Langfuse trace with the run id as its session. PydanticAI's instrumentation
sends each agent run, each model request (as a generation with its tokens and cost) and each tool
call; Kirke adds the run, every desk, writer and editor run, every source fetch (with whether it
came from the cache), every chart, the render and the store steps. `main.py trace <run>` prints
the trace's link and what it holds.

## Models, fallback and cost

| Role | Model | Fallback |
|---|---|---|
| main agent | Claude Sonnet 5.5, effort medium, prompt caching | DeepSeek Flash |
| desks, writers, editor | Claude Haiku 5.5, prompt caching | DeepSeek Flash |
| guard at the door | TypeSafe Jev 1.14 through OpenRouter | none (the question waits) |
| Studio scope gate | TypeSafe Jev 1.14 through OpenRouter (role guard) | none (the message goes to Kirke) |

| the owner's chat | Claude Sonnet 5.5, effort medium, prompt caching | DeepSeek Flash |

The roles are `config/models.yaml`; an agent names its role in its `agent.yaml`. Moving a role to
another model is one line there (environment variables no longer choose models). Every Claude
model is wrapped in a `FallbackModel` with the fallback behind it (`app/infra/llm/models.py`). Every run carries a spending cap (`RUN_COST_CAP_USD`,
`WEEKLY_COST_CAP_USD`); past it, the tools answer "budget" and the main agent wraps up with what it
has. The run's bill (each agent run and each paid data call) is stored on the run and printed by
`main.py runs`.

## The owner's chat and the playground

The owner can talk to Kirke: `python main.py chat` (every turn kept in `conversations` and
`conversation_messages`; `--conversation N` goes on with one, `--list` shows them). The chat agent
(`agents/chat/`) asks up to three desks a call, twice a turn, keeps facts the owner asks it to
remember (`memories`, shown in its instructions every turn) and turns a request for a full report
into a question with the `main.py answer N` command. A turn may spend `CHAT_COST_CAP_USD`.

`python main.py playground --agent desk_crowd` opens any agent in Pydantic AI's chat page on
127.0.0.1, with a real run state, to try an agent by hand. Neither is served by kirke-api, which
has no model keys by design; both run where the keys are (the worker container, or a laptop).

## Studio: the owner's web chat

`python main.py studio` serves `app/studio/` (FastAPI) and the page in `studio/` (React, built into
`studio/dist`) on port 8200; on the server it is the `kirke-studio` container behind Caddy and
Cloudflare Access (studio.kirkeai.org). Each request carries the Access token; the app checks it
against the team's keys, the application's AUD and `STUDIO_OWNER_EMAIL`, and refuses everything when
those are not set. `STUDIO_DEV_NO_AUTH=true` skips the login and binds 127.0.0.1 only.

- **A turn.** `POST /api/chat/{id}` runs the `kirke` agent and streams its answer as Server-Sent
  Events in the AI SDK data-stream format (Pydantic AI's Vercel adapter writes it; the page reads it
  with its own small reader). The turn is stored with its cost and mode in `conversation_messages`.
- **Tools.** Kirke asks the desks, the `kzai` sub-agent and the `research` sub-agent (Treg web search,
  page reading, any Treg tool over MCP), and puts its results on the board with `plot`, `stats`,
  `table`, `draw_chart` and `write_file`. Each card tool returns `{"ok": true, "card": ...}`.
- **Kirke's mind.** `agents/kirke/instructions.md` (about 3,900 words): who Kirke is (a behavioural-finance
  scientist and ABM specialist), how it reasons, what it knows about KZAI and how strong that evidence is,
  a routing map from each kind of question to the tool, desk, sub-agent and skill, and where web research
  may look. Ten skills load on demand: behavioural-finance, abm-methods, kzai-lab, market-structure,
  macro-fed, news-sentiment, game-theory, web-research, research-craft and charts.
- **Memory.** `memory_items` (fact, preference, decision, finding, hypothesis; pinned; full-text
  search). An index of about 6,000 characters is shown to Kirke every turn; `memory_search` finds the
  rest. The owner edits it in the page's Memory drawer.
- **Compaction.** When a chat's history passes `STUDIO_COMPACT_AT_TOKENS`, the `summarizer` role
  (Haiku) writes a summary into `conversation_summaries`; later turns read the summary and the
  turns after it. The summary works for any model, so a switch to DeepSeek keeps it.
- **Tracing.** One Studio turn is one Langfuse trace, `studio turn`, session `kirke-studio-<chat>`:
  `prepare` (the chat, KZAI's days), then `kirke run` with every model request as a generation (model,
  tokens, cost), every tool call, and each sub-agent (`kzai run`, `research run`, the desks) nested under
  the tool that asked it; the summary run when the chat is compacted. The root's output holds the turn's
  cost, mode and the agents' totals. Every model Kirke uses goes through Pydantic AI, so a DeepSeek or
  any other fallback call is a generation in the same tree.
- **Budget.** One monthly budget (`STUDIO_MONTHLY_BUDGET_USD`, $20) counts Studio turns, summaries
  and every other run (the weekly issue too). Below 70% Kirke uses the `studio` role (Sonnet); from
  70% Haiku (eco); from 95% DeepSeek with research off; at 100% paid tools stop. A turn may spend
  `STUDIO_TURN_CAP_USD`, a research call `STUDIO_RESEARCH_CAP_USD`.

## The owner's part

1. A weekly draft or an answer draft arrives by mail with its link.
2. The owner reads it and tells his Claude session "publish" or "send" (or "discard").
3. The session runs the command in the worker container on the server:

```bash
docker compose exec -T kirke-worker python main.py publish 12      # on the server, beside its compose file
```

## Tests

- `pytest`: free; real sources, real KZAI API, real Postgres (`kirke_test`), a memory store; the
  main agent's plumbing is driven by a scripted model.
- `pytest --paid`: the DeepSeek fallback, every desk once, a short answer end to end, and the
  twenty-question size evaluation (`evals/tier_sizing.py`, run by `tests/test_paid_tiers.py`).
- `tests/test_registry.py`: every agent builds from its spec; every desk is in the lead's and the
  chat's desk tables; the worker's schedule names real functions.
