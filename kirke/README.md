# Kirke

**Real markets. Simulated investors. Behavioural finance.**

Kirke is a behavioural finance research publication. It studies real market data beside KZAI's
society of simulated investors, and asks how agents form beliefs, make decisions and influence one
another under uncertainty. A team of agents writes two things: **Kirke Weekly**, a behavioural
finance research letter on kirkeai.org, and answers to the readers' questions the owner chooses.

Kirke Weekly is written by two agents. The **editor** (`agents/letter`) compares the week's candidate
findings, picks one, draws it and writes the letter. The **sceptic** (`agents/sceptic`) tries to explain
that finding away from the same record before it is written. Code computes and checks every figure, and
the owner approves every issue.

### Kirke Weekly

![Method figure. Real market data and the record of KZAI's 38 simulated investors go through six steps: code builds the record, code scans it, the editor agent states one claim, the sceptic agent tests it, code checks every figure and quote, and a person decides. A claim that fails the test is dropped and the next candidate is tried.](../docs/readme/kirke-method.png)

The same figure, with a worked example and the limits of the method, is on
[kirkeai.org/how-it-works](https://kirkeai.org/how-it-works).

| Step | Where it lives |
|---|---|
| 1 Record | `app/crowd/record.py` |
| 2 Scan | `app/crowd/signals.py` |
| 3 Claim | `agents/letter` |
| 4 Test | `agents/sceptic` |
| 5 Check | `app/agents/guards/letter.py` |
| 6 Decide | `main.py publish N` |

### Answers to readers

The seven-desk team answers questions. It also wrote issues 1 to 7, and still writes a weekly with
`--form classic`.

```mermaid
flowchart TB
    F([form on kirkeai.org]) --> Q["stored · the Jev guard reads it ·<br/>asker acknowledged · owner's daily list"]
    Q --> O{{the owner picks one}}
    O -->|main.py answer N| L
    L["main agent · Sonnet 5.5<br/>sizes the answer · loads skills · briefs · edits"]
    L --> D["7 desks · Haiku<br/>crowd · on chain · Ethereum · flows ·<br/>derivatives · macro · news"]
    D --> T[(tools and sources<br/>code computes every number)]
    L --> W["writers and editor · Haiku<br/>draw_chart"]
    L --> P["page · PDF<br/>a draft in R2"]
    P --> M([mail to the owner])
    M -->|send| A([the asker's mail])
```

- **Weekly issue.** The worker drafts it every Sunday for the Sunday-to-Saturday week that ended.
  The owner gets a mail with the draft's link and says "publish"; only then is it issue N.
- **Questions.** Stored, read by the Jev guard, acknowledged ("within two days"), listed for the
  owner once a day. Nothing is answered by itself. The owner picks one; the agents answer it; the
  owner reads the draft and says "send".
- **Night mail.** One hour after KZAI's night run (01:17 UTC) the owner gets one short mail per closed day, computed in
  code from KZAI's API (no model): the verdict and its meter, a dot per person by temperament, the
  day in lines, the last 14 verdicts. When the day is still missing at 02:30 UTC, a mail says so.
- **The desk team.** The main agent (Sonnet 5.5) decides the size of the answer (short answer, short
  analysis, medium report, long report, classic weekly issue), loads the skills that size needs, briefs the
  desks in parallel, writes the thesis and outline, has Haiku writers write the sections (their
  own headings; no fixed template) and a Haiku editor check them. Every figure is computed by code
  and cited to an evidence row. Every chart is drawn from the run's own data and written to R2.
  Every Claude model falls back to DeepSeek Flash. Every run is one Langfuse trace.

The full design is in [docs/architecture.md](docs/architecture.md).

## Where things live

| You want to change | Look in |
|---|---|
| what an agent is told | `agents/<name>/instructions.md` (desks: `agents/desks/<desk>/`) |
| an agent's model, tools, skills, limits, output check | `agents/<name>/agent.yaml` |
| which model a role uses (lead, desk, writer, editor, guard, chat) | `config/models.yaml` |
| a skill | `skills/<name>/SKILL.md` |
| a workflow | `app/workflows/agentic/<flow>/flow.py` (a model decides) or `app/workflows/deterministic/<flow>/flow.py` (plain code) |
| what the worker runs, in what order | `SCHEDULE` in `app/workflows/__init__.py` |
| add an agent or a desk | the recipe in [agents/README.md](agents/README.md) |

## Commands

| Command | Does |
|---|---|
| `main.py worker` | stays up: questions (read, acknowledge, daily list), the night mail and the Sunday weekly draft |
| `main.py questions` | questions from the site that wait for a person |
| `main.py answer N [--note "..."]` | the agents answer question N; the owner gets the draft |
| `main.py weekly [--start --end --note --form classic\|letter]` | draft the weekly issue now; `letter` is the short form led by one behavioural finding (`weekly_form` defaults to `letter`, use `--form classic` for the old format) |
| `main.py runs` | the latest runs: kind, status, size, window, cost, title |
| `main.py publish N` | the weekly draft of run N becomes the next issue |
| `main.py reprint weekly/drafts/<secret> [--force]` | print that stored draft page and store only its `report.pdf` |
| `main.py send N` | mail the answer of run N to the person who asked |
| `main.py discard N` | drop a draft |
| `main.py trace N` | run N's Langfuse trace: link, agents, tool calls, model calls, tokens |
| `main.py close N` | a question has been dealt with, without an answer |
| `main.py digest` | mail the owner the new questions now |
| `main.py daily-mail [DAY] [--coin eth] [--dry-run]` | the night mail for a closed KZAI day now, one combined letter for all scheduled markets (from kzai-jobs CROWD_SYMBOLS at build time) or `--coin` alone (`--dry-run` prints a template preview without model or mail calls) |
| `main.py chat [--conversation N] [--list]` | talk to Kirke (owner only); every turn is kept in the database |
| `main.py playground [--agent NAME] [--port 7932]` | any agent in a browser chat, on 127.0.0.1 only |
| `main.py studio [--port 8200]` | Kirke Studio, the owner's web chat (login: Cloudflare Access; `STUDIO_DEV_NO_AUTH=true` for this machine only) |

On the server the owner's word becomes:

```bash
docker compose exec -T kirke-worker python main.py publish 12      # on the server, beside its compose file
```

## Run locally

From `kirke/`, with Python 3.11 and Docker. Settings come from the one `.env` at the repo root
(gitignored; names in `.env.example`). Kirke has its own virtual environment in `kirke/venv`, made
once. `docker compose up -d` starts a local Postgres on 127.0.0.1:5443.

Linux and macOS:

```bash
python3 -m venv venv
./venv/bin/python -m pip install -r requirements.txt
docker compose up -d
./venv/bin/python -m alembic upgrade head
./venv/bin/python main.py answer 7
```

Windows (PowerShell):

```powershell
python -m venv venv
.\venv\Scripts\python.exe -m pip install -r requirements.txt
docker compose up -d
.\venv\Scripts\python.exe -m alembic upgrade head
.\venv\Scripts\python.exe main.py answer 7
```

The commands below are written for Linux and macOS (`./venv/bin/python`); on Windows use
`.\venv\Scripts\python.exe`.

Files always go straight to the R2 bucket `kirke-reports` over the S3 API (`R2_ENDPOINT`, `R2_ACCESS_KEY_ID`,
`R2_SECRET_ACCESS_KEY`); there is no local folder. The site's Worker only reads the bucket.

Studio's page, from `kirke/studio/` (Node 22): `npm ci && npm run build` once (the server reads
`studio/dist`), or `npm run dev` on port 5184 beside `STUDIO_DEV_NO_AUTH=true main.py studio`.
Studio needs `STUDIO_OWNER_EMAIL`, `CF_ACCESS_TEAM_DOMAIN` (`<team>.cloudflareaccess.com`) and
`CF_ACCESS_AUD` (the Access application's AUD tag) in `.env` on the server.

## Deploy

A push to `main` that changes `kirke/` builds the image, pushes it to GHCR, writes the server's `.env`
from the repo's `PROD_ENV` secret, runs the migrations on the server and restarts `kirke-api`,
`kirke-worker` and `kirke-studio` (`.github/workflows/deploy-kirke.yml` at the repo root). The server keeps only that
`.env` and the compose file.

## Test

```bash
./venv/bin/python -m pytest
./venv/bin/python -m pytest --paid
```

The free suite runs on real sources, the real KZAI API and a real Postgres, with a memory store and a
scripted model for the main agent's plumbing. `--paid` adds the DeepSeek fallback, every desk once, a
short answer end to end and the twenty-question size evaluation (`evals/`; alone:
`python -m evals.tier_sizing`).


### Night note

The daily worker requests one English headline and paragraph across all verified markets after
the waiting window or once all closes arrive. Only aggregates and up to six earlier days of
verdicts go to the model. The three examples live in
`app/workflows/deterministic/daily_mail/night_note.txt`. Routes in `config/models.yaml` are tried
once each (22 seconds per attempt), stopping at the first valid response. The template covers
missing keys, invalid output, timeouts and empty nights. Numbers are inserted from named fields,
not copied from generated text. This checks values, not every interpretation.
The subject and per-market data remain deterministic. The outbox saves the chosen copy before
sending and keeps `note_source` after delivery. Mail retries reuse that copy.
