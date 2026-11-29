# KZAI and Kirke

One repository, five modules side by side. Each module deploys on its own, and only when its
own folder changes on `main`.

```mermaid
flowchart LR
    subgraph repo[kzai-finance]
        K[kzai/]
        R[kirke/]
        KS[kzai-site/]
        RS[kirke-site/]
        M[kzai-mcp/]
    end
    K -->|deploy-kzai| S1[(server · kzai-api + kzai-jobs)]
    R -->|deploy-kirke| S2[(server · kirke-api + kirke-worker)]
    KS -->|deploy-kzai-site| C1[Cloudflare · kzai.org]
    RS -->|deploy-kirke-site| C2[Cloudflare · kirkeai.org]
    M -->|deploy-kzai-mcp| C3[Cloudflare · mcp.kzai.org]
    S1 -. read-only API .-> C1
    S1 -. read-only API .-> C3
    S1 -. read-only API .-> S2
    S2 -. desk API .-> C2
```

| Module | What it is | Runs where |
|---|---|---|
| [`kzai/`](kzai/README.md) | **KZAI.** A simulated crowd of named investors reads the day's paper, talks, and places one order each; a ledger turns their money into the day's verdict. Python, its own database and migrations. | server: the nightly run, the wake-ups and the read-only API (api.kzai.org) |
| [`kirke/`](kirke/README.md) | **Kirke.** A team of agents writes a weekly research letter on Bitcoin and on KZAI's crowd, and answers readers' questions the owner picks. Reads KZAI only through its API. Python, its own database and migrations. | server: the desk API (api.kirkeai.org) and its scheduled jobs |
| [`kzai-site/`](kzai-site/README.md) | **kzai.org.** Shows what the crowd did, said and scored. Every live number comes from the KZAI API. | Cloudflare Worker `kzai-site` |
| [`kirke-site/`](kirke-site/README.md) | **kirkeai.org.** Kirke Weekly, the answers, and the question form. | Cloudflare Worker `kirke-site` |
| `kzai-mcp/` | **mcp.kzai.org.** An open, read-only MCP server over the KZAI API. Embeds the guide at `kzai-site/public/skills/kzai/SKILL.md`. | Cloudflare Worker `kzai-mcp` |

A new module (Tiresias, …) is a new folder beside these, with its own `deploy-<module>.yml`.

## Deploys

`.github/workflows/deploy-<module>.yml`, one per module. A change in `kirke-site/` deploys
`kirke-site` and nothing else; a pull request that touches two folders deploys those two.
Every deploy can also be started by hand: Actions → the workflow → Run workflow.

Work goes `dev` → pull request → `main`.

## Secrets: one file

```
.env           local values, for runs on this computer      (never committed)
.env.prod      server values                                 (never committed)
.env.example   the same names with no values                 (committed)
```

`.env.prod` lives in GitHub as one secret: **Settings → Secrets and variables → Actions →
`PROD_ENV`**. To add or change a key:

1. change the line in `.env.prod` (and in `.env` if a local run needs it),
2. copy the whole file into `PROD_ENV` (Update),
3. run the deploy of the module that uses it.

KZAI and Kirke get everything above the `DEPLOY-ONLY` line. The sites and MCP take only their
own keys (`KZAI_API_KEY`; `KIRKE_API_KEY`, `TURNSTILE_SECRET`). The lines under `DEPLOY-ONLY`
(server ssh key, Cloudflare token) are for GitHub only and never reach the server.

## Local runs

| Module | From | Command |
|---|---|---|
| KZAI | `kzai/` | `../venv/Scripts/python.exe scripts/daily_run.py`, `main.py <command>`, `pytest` |
| Kirke | `kirke/` | `./venv/Scripts/python.exe main.py <command>`, `-m pytest` (its own `kirke/venv`) |
| kzai-site, kirke-site | the folder | `npm run dev`, `npm run preview:worker` |
| kzai-mcp | `kzai-mcp/` | `npm run dev` |

Each reads the one `.env` at the root. Each Python module keeps its own database and
`alembic/`; their migrations never meet. The KZAI and Kirke deploys run their own migrations
before they restart, and wait until `/health` answers with the new commit.
