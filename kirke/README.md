# Kirke

A report desk. One question about Bitcoin and KZAI's simulated crowd comes in with an email;
a three-page report goes out as a web page, a PDF and a mail summary.

```mermaid
flowchart LR
    Q([question + email]) --> queue
    subgraph shell [shell · plain code]
        queue[queue<br/>5 a day · FIFO] --> classify
        classify --> prepare[prepare<br/>KZAI day cache]
        review[review seam] --> render[render<br/>page · PDF · mail]
        render --> approve{{manual approval<br/>first 20}}
    end
    subgraph agent [main agent · kirke]
        plan --> collect[collect · compute · chart<br/>code, in parallel]
        collect --> write[ReportDraft]
        write --> gate{validator}
        gate -- retry --> write
    end
    prepare --> plan
    gate -- ok --> review
    collect -.-> E[(evidence)]
    approve --> send([send, by hand])
```

```mermaid
flowchart TB
    kirke[kirke · Sonnet 5.5<br/>skills/report/SKILL.md] --> T[12 tools + compute]
    kirke --> R[researcher · Haiku 5.5<br/>search, scrape]
    kirke --> C[crowd analyst · Haiku 5.5<br/>KZAI, arithmetic]
    cls[classifier · Haiku 5.5]
    kirke -. Claude cannot answer .-> D[DeepSeek Flash]
    R -.-> D
    C -.-> D
    cls -.-> D
```

## Questions left on the site

Nothing is answered by itself. A question and an email are stored and wait for a person.

```mermaid
flowchart LR
    F([form on kirkeai.org]) --> API[kirke-api<br/>stores it: received]
    API --> W[kirke-worker]
    W --> J[guard · Jev<br/>scope, kind, size]
    W --> A([mail to the asker:<br/>we have your question])
    W --> D([one mail a day to the owner:<br/>new questions and emails])
    D --> O{{the owner decides}}
```

Five questions a day, one open question per email. `main.py questions` lists what waits, `main.py close N` marks one as dealt with.

| Page | Holds | Colour |
|---|---|---|
| 1 Answer | question, thesis, short answer, three findings, market strip, price with the crowd's verdicts | |
| 2 Crowd | said vs did, net flow or flow by temperament, traces of the day, similar days | sea blue: KZAI data |
| 3 Context | macro strip, three news items, what would prove it wrong, sources, method | terracotta: Kirke's research |

## Layout

```
main.py            the command line
desk/
  config/          settings: models, limits, capacity
  intake/          subscribers, requests, the queue's rules
  kzai/            read-only API client, temperament views, day cache
  crowd/           arithmetic over KZAI days
  market/          price, candles, indicators, macro, mood, stablecoins
  research/        web search, page reading
  evidence/        every datum as a row: source, url, retrieved_at, payload
  charts/          the catalogue, the brand theme, the fonts
  agents/          classifier, kirke, researcher, crowd analyst, tools, validator
  report/          draft types, limits, sheet, template, PDF, mail, words
  pipeline/        collect, review seam, deliver, the run
  infra/           db, models, tracing, Treg, mail, storage
prompts/           classifier, researcher, crowd analyst
skills/            report, kzai
alembic/           migrations
tests/             real KZAI API, real sources, real Postgres
```

## Run

```bash
docker compose up -d
```

```bash
./venv/Scripts/python.exe -m alembic upgrade head
```

```bash
./venv/Scripts/python.exe main.py report "BTC bir haftada %10 düştü. Kalabalık panikledi mi?" --email you@example.com --lang tr
```

| Command | Does |
|---|---|
| `main.py ask "..." --email --lang` | puts a question in the queue |
| `main.py work` | runs the queue once |
| `main.py report "..." --email --lang` | asks as the owner and writes now |
| `main.py list` | reports and their status |
| `main.py approve N` | approves report N |
| `main.py render N` | prints report N again from its row |
| `main.py send N` | mails an approved report |
| `main.py questions` | questions from the site that wait for a person |
| `main.py close N` | a question has been dealt with |
| `main.py digest` | mails the owner the new questions now (the worker does it once a day) |

Files land in `storage/kirke-reports/u/{code}/{yymmdd}-{rid}/` (`index.html`, `report.pdf`,
`c1..cN.png`, `meta.json`), the unsent mail summary in `storage/mail/`.

## Deploy

A push to `main` builds the image, pushes it to GHCR, runs the migrations on the server and restarts
`kirke-api` and `kirke-worker` (`.github/workflows/deploy.yml`). The server keeps only `/srv/kirke/.env`
and the compose file; report files live in R2, written through the site.

## Test

```bash
./venv/Scripts/python.exe -m pytest
```

```bash
./venv/Scripts/python.exe -m pytest --paid
```
