# Plan 004 — Simulation Persistence (WS2)

> **Status:** ✅ Shipped · **Date:** 2026-07-19 · **Cost:** 2 live simulation runs (~cents)
> **Type:** Roadmap slice — Phase 3A, Month 1, WS2 ([ROADMAP §6](../ROADMAP.md#ws2--simulation-persistence))
> **New table.** Run `alembic upgrade head` before using the simulation commands.

---

## 1. Goal

Until now every simulation run was printed to the terminal and lost. This was the single
largest gap in the product: [ROADMAP §9.2](../ROADMAP.md#92-value-proposition-canvas) names
*"everyone claims accuracy; no one shows a track record"* as the strongest customer pain and
*"public validated track record"* as the strongest differentiator — and neither can exist until
runs are stored.

WS2 gives the simulation a memory. `python main.py simulation` now leaves a durable row that WS3
can score, WS5 can render, and M3 automation can grow hands-free.

---

## 2. The append-only decision (the one that matters)

The existing three tables use a `(symbol, date)` composite PK so upserts are idempotent. Copying
that here would have been the obvious move — and it would have been wrong.

LLM output is stochastic. Under a `(symbol, date)` key, re-running 2026-07-18 silently **rewrites
yesterday's verdict**, and a track record whose history can be rewritten is not a track record at
all. It is precisely the "trust me" black box the product exists to be an alternative to.

So `simulation_runs` is an **append-only log**:

| | |
| :-- | :-- |
| Primary key | `run_id` UUID, minted fresh per run |
| `(symbol, simulation_date)` | a **non-unique** index — not a key |
| Conflict target on upsert | `run_id` **only** — re-persisting the same record object is idempotent; a genuinely new run of an already-simulated day inserts a second row |
| Who picks the "real" run for a day | the WS3 evaluator, by policy — never the database, by accident |

Two tests defend this: `test_two_runs_same_day_both_survive` (against real Supabase) and
`test_simulation_runs_is_an_append_only_log` (asserts the index is non-unique, so a future
"let's make this a composite PK like the others" refactor fails loudly).

---

## 3. Other design decisions

| # | Decision | Rationale |
| :-- | :-- | :-- |
| D3 | **Hybrid storage** — extracted scalar columns *and* a full `payload JSONB` | Scalars keep the evaluator and app pages on plain indexed SQL; the payload holds `SimulationResult.model_dump(mode="json")` so WS5 can render personality cards, MM/GT panels and scenarios without a migration per feature. Verified: a stored payload replays into an equal `SimulationResult`, all 6 decisions intact. |
| D4 | `SIMULATION_ENGINE_VERSION = "phase3a-ws4"` | WS4 rewrote the MM/GT prompts, so pre- and post-WS4 runs are **not comparable**. The evaluator must be able to segment by engine version. Bump the constant by hand whenever prompts or aggregation math change. The roadmap's `"phase2-mvp"` placeholder was already stale on arrival. |
| D5 | **A failed write is a warning, never an exception** | By the time we persist, the run has already cost real LLM money. `persist_simulation_result()` returns `None` on failure and the caller keeps its result; the CLI prints `NOT STORED` rather than dying. |
| D6 | Persist **after** the chain, never inside it | [infra/db/AGENTS.md](../../infra/db/AGENTS.md) rule 2: never hold a UoW block open across an LLM call. The chain stays pure; `main.py` and the report chain own the write. |
| D7 | `core` stores `payload` as a plain `dict` | `core` may not import `ai`. Only the caller knows the dict came from a `SimulationResult`. |
| D8 | `fetch_by_date` returns a **list** | Multi-run days are the normal case under an append-only log, not an edge case. A `| None` return would have been a lie WS3 had to work around. |

---

## 4. Files

**Domain (`core/`)**
- `core/domain/simulation_record.py` (new) — `SimulationRunRecord`
- `core/domain/repositories.py` — `ISimulationRepository`; `IDataStore` += `upsert_simulations`,
  `fetch_simulations`, `fetch_all_simulations`, `fetch_all_prices` (the last for WS3's realized-direction labelling)
- `core/domain/unit_of_work.py` — `simulations` slot

**Infra** — cloned from the `PriceORM → mapper → repository → UoW → DataStore` chain
- `infra/db/models.py` — `SimulationORM`
- `infra/db/mappers/simulation_mapper.py` (new)
- `infra/db/repositories.py` — `SimulationRepository`
- `infra/db/uow.py`, `infra/db/store.py` — wiring
- `alembic/versions/20260719_0003_add_simulation_runs.py` (new)

**Wiring**
- `ai/chains/financial_simulation_chain.py` — `SIMULATION_ENGINE_VERSION`,
  `simulation_result_to_record()`, `persist_simulation_result()`
- `main.py::handle_simulation_command` — persists, prints the `run_id`
- `ai/chains/daily_report_chain.py` — persists in the existing `simulate` branch

---

## 5. Tests

| File | Covers |
| :-- | :-- |
| `tests/unit_tests/db_tests/test_simulation_repository.py` (new, 10 — real Supabase) | round-trip; payload replays into an equal `SimulationResult`; **two runs same day both survive**; re-upsert of one `run_id` is idempotent; range/latest/by-date queries; NULL herding survives; `delete_by_date` raises `NotFoundError`; DataStore facade |
| `tests/unit_tests/simulation/test_simulation_record.py` (new, 9 — pure) | every scalar mapped; herding + ML echoes carried; NULL stays NULL; engine version stamped; distinct `run_id` per call; payload round-trip; **persist returns `None` instead of raising when the store explodes** (D5) |
| `tests/unit_tests/db_tests/test_db_schema.py` (extended) | `simulation_runs` in the table set; PK is `run_id`; index is non-unique; herding columns nullable |

`266 passed, 49 skipped` (`tests/unit_tests/` + `tests/integration_tests/simulation` with `--run-db`).
The DB tier is opt-in: `pytest --run-db`.

---

## 6. Verification

```bash
venv/Scripts/python.exe -m alembic upgrade head        # 20260227_0002 -> 20260719_0003
venv/Scripts/python.exe -m pytest tests/unit_tests/ --run-db -q
```

Two live runs, both persisted:

| Date | run_id | engine | bias | herding (head / capital) |
| :-- | :-- | :-- | :-- | :-- |
| 2026-07-18 | `29f7c721…` | `phase3a-ws4` | bullish 0.47 | +0.167 / +0.114 |
| 2026-07-19 | `f4d2d3c8…` | `phase3a-ws4` | bullish 0.19 | −0.167 / −0.075 |

The stored payload replays into a `SimulationResult` with all 6 personality decisions intact.

**Cost note.** The budgeted backdated run was moved from 2026-07-05 to **2026-07-18**: 07-05's
30-day window was only 16/31 cached, so the analysis chain would have fetched ~30 extra news and
sentiment days before the simulation even started. 07-18 was 29/31 cached and is equally scoreable
(its realized direction is known from today's close), at a fraction of the cost.

**The planned third run was not spent.** It existed to prove that two runs of the same day both
survive — which `test_two_runs_same_day_both_survive` already proves against the same real
database, and `test_each_call_mints_a_distinct_run_id` covers the fresh-`run_id`-per-invocation
half. Paying for a third chain execution would have re-verified passing tests.

**Observed during the live runs:** the game theorist reasoned explicitly on the WS4 inputs —
*"Herding intensity is low and excess kurtosis is negative"* — confirming that plan 003's prompt
wiring works end to end on real data, not just in tests.

---

## 7. What this unblocks

- **WS3** — `evaluate` reads `fetch_all_simulations` + `fetch_all_prices`; `ml_prediction` on each
  row is the XGBoost baseline column, and `engine_version` lets the evaluator refuse to mix engines.
- **WS5** — every page reads persisted rows, so browsing the app costs $0. The dashboard renders
  from `payload`; Track Record aggregates the scalar columns.
- **M3** — a scheduled daily run now accumulates a track record without supervision.

---

*For informational purposes only. Not financial advice.*
