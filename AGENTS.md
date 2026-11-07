# Repo Guide

Documentation is the root `README.md` (figures, little text) and this file. There are no plan or note files: a plan lives in its pull request, and the code and its docstrings are the truth after merge. Do not add prose documents under `docs/` (`docs/paper/` holds the published post-mortems, `docs/readme/` the README figures). Do not name plans, stages or a specific coin in code comments.

## The domains
All code is under `app/`, one folder per domain, and no name repeats.

| Folder | Holds | Knows nothing about |
| :--- | :--- | :--- |
| `app/finance/` | wallet, order, ledger, caps, reflexes, income, flows and verdict, market maker, payoff matrix | people, coins, models |
| `app/market/` | asset registry, `MarketDay`, calendar, `prices/`, `newspaper/`, `sentiment/`, `analytics/` | people |
| `app/people/` | one person: identity, agent, prompt stack, decide, validator, tools, talk, reflect, memory, `personas/` | society, crowd |
| `app/society/` | people together: ties, attention draw, feed and messages, evening and Sunday rounds, belief roll-up | finance, market |
| `app/crowd/` | one day: `chain.py`, what a person reads (`inputs.py`), population, `persona.yaml` contract, analyst, audit, `wallets.py` where people meet money | |
| `app/evaluation/` | scoring stored runs | |
| `app/api/` | the read-only endpoints the kzai.org site reads | |
| `app/infra/` | `db/`, `llm/`, `prices/` (providers), `mail/`, `services/` (Treg, Tavily, CoinGecko search, tracing) | |
| `app/config/` | `settings.py`, `ai_settings.py`, `pricing.py` | |
| `app/shared/` | errors, logger, symbols, text helpers | |

Entry points stay at the root: `main.py` (CLI) and `scripts/`.

**The import rule is enforced by `tests/unit_tests/test_layers.py`.** Add a module to the folder whose question it answers: if it needs both a person and money, it belongs in `app/crowd`. The market hands the crowd one contract, `app/market/market_day.py::MarketDay`, loaded by `load_day.py`; the crowd never imports newspaper, sentiment or provider code.

The CLI exposes `crowd`, `crowd-day`, `crowd-evaluate`, `personas-sync`, `personas-show`, `personas-onboard`, `assets-register`, `newspaper`, `metrics` and `evaluate`; run `python main.py <cmd> --help` for flags. Do not restate flag lists here.

## Rules
1. **Never hold a DB session open during a model call.** Close the unit of work first.
2. **Sync clients stay off the event loop.** Wrap yfinance and CCXT calls in `asyncio.to_thread()`.
3. **Cache-first.** Agents check the store before calling an outside API; only missing dates fetch.
4. **`AI_SETTINGS` is the single source of truth for models.** Never hardcode a model name in an agent or service.
5. **Upsert inputs, append runs.** `prices`, `sentiments`, `daily_newspapers`, `personas` use `ON CONFLICT DO UPDATE`. `crowd_runs`, `persona_days`, `persona_messages`, `persona_beliefs`, `persona_tool_calls` are append-only and never rewritten; a person's current state is their latest row for that population and symbol.
6. **Agents never raise.** Catch, log a warning, return a valid fallback.
7. **Pydantic for all schemas**, never dataclasses or raw dicts for contracts.
8. **Prompts live with their domain.** Persona texts in `app/people/personas/`, decide and checklist prompts in `app/people/`, the analyst prompt in `app/crowd/`, newspaper and sentiment prompts in `app/market/`. Never inline a prompt in a service.
9. **Model services expose one method: `execute(prompt: str)`.** `prompt` is a `json.dumps({...}, ensure_ascii=False)` string; the docstring defines the schema.
10. **`ensure_ascii=False`** on every `json.dumps()` that reaches a model.
11. **Never cut what a person reads or writes.** No `[:n]` on journals, posts, evidence, pages or tool results. The one budget is the digest's input (`newspaper_digest_prompt.py`), which guards the model's price tier and context limit.
12. **`IFinancialDataProvider` hides provider formats.** Callers pass Binance-style symbols (`ETHUSDT`); `app/market/assets.py` holds each provider's name for a coin. An unknown symbol fails fast with `UnknownAssetError`.
13. **Statistics are nullable, never invented.** Too short a window is `None` and renders `n/a`, never 0.
14. **One implementation of `stylized_facts_distance`:** `app/market/analytics/stylized_facts.py`.
15. **One LangSmith tree per symbol-day.** `scripts/daily_run.py::run_symbol_one` is the root; new entry points get `@traceable` with `process_inputs=drop_store`, and free-tier tests run with tracing off.
16. **Never print, log or commit a key.** Keys are read only through `app/config/settings.py`.

## Crowd invariants
- **No language model votes on the verdict.** It is `app/finance/flows.py::verdict_from_flow` over ledgered orders; the analyst note explains it afterwards and never feeds back.
- **Every order passes the ledger.** `app/finance/ledger.py` applies caps, fees and state; a person returns an intent, never money.
- **Reflexes run before anyone is asked.** `app/finance/reflexes.py` evaluates each holder's stop, target, band and DCA on the marked wallet; the first that applies is the day's order and no model is called. `app/finance/income.py` adds scheduled deposits first; they are disclosed and never counted as flow or P&L.
- **Evidence or HOLD.** An answer whose quotes are not in the person's pages, or whose numbers are not in their input, is repaired once and then stored as a flagged HOLD (`app/people/validator.py`, numbers in words: `grounding.py`).
- **Words travel along edges; money never does.** A post reaches followers, a DM its friend, a group message the group: next day, or the same day from Round A to Round B (`app/society/messages.py`). An asleep person is a HOLD with `order_source="asleep"`, no call, counted in `heads_asleep`.
- **Belief is reported beside the verdict, never in it.** A bullish crowd with a bearish verdict is a finding, not a bug.
- **Memory is facts first, beliefs second, and neither touches the ledger.** `app/people/experience.py` computes facts from a person's own rows; Sunday's beliefs are kept only if they name a fact verbatim; caps and reflexes can never change because of a belief.
- **Every run is audited** against a frozen rule table (`app/crowd/checklist_audit.py`). A failed audit never sinks a run. Rule versions are frozen: add one, never edit one.
- **A stored day must replay to the same numbers** (`tests/unit_tests/crowd/test_stored_day_replay.py`). `app/society/seeds.py` keeps seeded draws on the names the populations were minted under.

## People and coins
- **A person is a folder.** `app/people/personas/<population>/<CODE>/` holds `persona.yaml`, `card.md`, `voice.md`; `main.py personas-sync --apply` upserts it. Change a person by editing the folder in a reviewed diff, never by writing the row. A person's history with a coin can live in their card; numbers never do.
- **Populations are versioned by roster only:** `crowd-v1` (36, closed record), `crowd-v2` (38, live).
- **A coin is one row in `app/market/assets.py`** (`main.py assets-register`), and `CROWD_SYMBOLS` chooses what the daily run simulates. A ledger is keyed by population and symbol, so a new coin starts from fresh dollars.
- **Old rows stay as stored.** JSON written before the 2026-11 rename keeps its keys; `app/infra/db/mappers/crowd_mapper.py` reads them. That is the only place old names exist.

## New crowd behaviour
Pure rule first (`app/finance`, `app/society`), then the prompt, then the agent. The daily numbers must never depend on a model call succeeding.

## Cloud sessions (Claude Code on the web)
- The container has **HTTPS egress only**: no TCP to Supabase.
- `.claude/hooks/session-start.sh` starts a local PostgreSQL on port 5433, migrates it and points `SUPABASE_CONNECTION_STRING` at it.
- Read production through the Supabase MCP. Production migrations go through `scripts/alembic_via_https.py` (offline SQL over HTTPS; dry run by default). The daily pipeline is never launched from a cloud session.

*For informational purposes only. Not financial advice.*
