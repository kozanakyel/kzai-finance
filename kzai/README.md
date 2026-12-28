# KZAI

**From individual decisions to collective behaviour.**

An agent-based market simulation. Thirty-eight named people with wallets, memories and changing social ties read the day's paper, talk to each other and decide whether to trade. A ledger fills their orders and computes one verdict per coin per day; no model votes.

<img src="docs/readme/worlds.svg" width="100%" alt="People, the market and money are three separate domains. Where all three overlap is one crowd day.">

## A person

<img src="../docs/readme/person.png" width="100%" alt="The layers of a crowd-v3 prompt, from shared rules through a written life, its facts, memories, monthly and weekly notes, to the person's own voice. Outside the model: wallet, reflexes, tools, relations and the day.">

Each person is a folder: `app/people/personas/<population>/<CODE>/`

## The feed

<img src="docs/readme/feed.svg" width="100%" alt="Early movers post to their followers the same day, friends send direct messages, groups talk in the evening. Words never move money.">

## The money

<img src="docs/readme/money.svg" width="100%" alt="Money stacks from each person's wallet, reflexes, limits and ledger up to the crowd's flows, the market maker's book and one verdict.">

## A day

<img src="docs/readme/day.svg" width="100%" alt="One day runs around a circle: market inputs, wallets, who looks, two rounds of decisions, ledger, evening talk, then store. Tomorrow starts from what was stored.">

## The code

<img src="docs/readme/code.svg" width="100%" alt="One folder per domain under app. Imports only go down, and a test enforces it.">

## Run it

From `kzai/`, with Python 3.11 and a Postgres in `DATABASE_URL` (the one `.env` at the repo root; <!-- pragma: allowlist secret -->
names in `.env.example`). KZAI uses the virtual environment at the repo root. <!-- pragma: allowlist secret -->

```bash
python3 -m venv ../venv && source ../venv/bin/activate    # Windows: python -m venv ..\venv; ..\venv\Scripts\activate
pip install -r requirements.txt
python -m alembic upgrade head

python scripts/daily_run.py --skip-if-exists              # the scheduled day
python scripts/daily_run.py --symbols STRKUSDT --no-mail  # another coin
python main.py assets-register --symbol ARBUSDT           # add a coin
python main.py inputs-show --date 2026-12-28              # check the kept model inputs of a day (docs/model-inputs.md)
uvicorn app.api.main:app --port 8000                      # the API
python -m pytest                                          # free tests
```

## Verify the public record

```bash
python scripts/verify_record.py                  # public_hash + chain digests from kzai.org/api
python scripts/verify_record.py --rpc-url https://starknet-sepolia-rpc.publicnode.com \
       --contract 0x07716c5c7b726d79b3c7ff6231c96113c3bf46007fbd95382cc19bab03740ff6
```

Stdlib only. `full_hash` is private. See [`../contracts/seal_registry/README.md`](../contracts/seal_registry/README.md).

## Papers

[Who Called the Sell-Off?](docs/paper/v4/kzai-v4-postmortem-v1.0.pdf) · [Replication materials](docs/paper/v4/README.txt)

[When Six Agents Always Have an Opinion](docs/paper/kzai-v1-postmortem-v1.0.pdf) · [Thirty-Six Personas, Six If-Statements](docs/paper/v2/kzai-v2-postmortem-v1.0.pdf) · [A Society Layer for LLM Market Agents](docs/paper/v3/kzai-v3-postmortem-v1.0.pdf)

<sub>For informational purposes only. Not financial advice. No accuracy claims.</sub>
