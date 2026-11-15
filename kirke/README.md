# Kirke

A weekly research letter on Bitcoin and KZAI's simulated crowd, written by agents, and a desk
that collects readers' questions.

What runs today: questions left on kirkeai.org are stored, read by the Jev guard, acknowledged,
and listed for the owner once a day. Nothing is answered by itself.

```mermaid
flowchart LR
    F([form on kirkeai.org]) --> API[kirke-api<br/>stores it: received]
    API --> W[kirke-worker]
    W --> J[guard · Jev<br/>scope, kind, size]
    W --> A([mail to the asker:<br/>we have your question])
    W --> D([one mail a day to the owner:<br/>new questions and emails])
    D --> O{{the owner decides}}
```

The agent that writes the weekly issue and answers chosen questions lives under `app/` and is
being built now; its design is in `docs/architecture.md` once it lands.

## Run

```bash
docker compose up -d
```

```bash
./venv/Scripts/python.exe -m alembic upgrade head
```

| Command | Does |
|---|---|
| `main.py worker` | stays up: reads new questions, acknowledges them, mails the owner a daily list |
| `main.py questions` | questions from the site that wait for a person |
| `main.py close N` | a question has been dealt with |
| `main.py digest` | mails the owner the new questions now |

## Deploy

A push to `main` builds the image, pushes it to GHCR, runs the migrations on the server and restarts
`kirke-api` and `kirke-worker` (`.github/workflows/deploy.yml`). The server keeps only `/srv/kirke/.env`
and the compose file; files live in R2, written through the site.

## Test

```bash
./venv/Scripts/python.exe -m pytest
```

```bash
./venv/Scripts/python.exe -m pytest --paid
```
