# Test Guide

## Style
- Prefer async pytest functions (`async def test_*`); keep tests function-based, no test classes.
- `pytest.ini` sets `asyncio_mode = auto` — no `@pytest.mark.asyncio` decorator needed.

## Mock Policy (tiered — this is the important rule)
**Real-data by default for `db` / `network` / `cost` tiers** (real Supabase, real APIs) — these catch divergence between mock and prod, so **never mock inside a `db`/`network`/`cost` test.** **Hermetic `free`-tier tests MAY mock at the service level** (`AsyncMock` on `*Service.execute`) so the fast feedback loop costs nothing — this is how the crowd and newspaper unit tests run.

## Cost Tiers
Every test is auto-classified in `conftest.py` into one tier; a bare `pytest` runs **only `free`** ($0, offline, deterministic). Opt into paid/networked tiers with flags:

| Command | Adds |
| :-- | :-- |
| `pytest` | `free` only |
| `pytest --run-db` | real Supabase DB tests |
| `pytest --run-net` | free external APIs needing internet (Binance/yfinance/ccxt) |
| `pytest --run-cost` | **PAID** LLM / scraper / embedding tests |
| `pytest --run-all` | everything (**real money**) |

Classification is by path/filename heuristic in `_resource_tier` (see `conftest.py`). To force a tier, put `pytestmark = pytest.mark.cost` (or `db`/`network`) at the top of the file — an explicit marker always beats the path heuristic. To make a non-cost tier run by default, add it to `_DEFAULT_ON` in `conftest.py`.

## Fixtures
Shared fixtures live in `conftest.py` (`real_store`, `db_session` with NullPool, per-repo fixtures). Use them before writing local ones.
`tests/unit_tests/crowd/conftest.py` is autouse for the crowd tests: it replaces the chain's `talk_service_factory` with a canned reply and wakes everyone (`looks_today` → True), so a bare `pytest` never reaches a model through the evening round and the stage 1–4 pins do not depend on the attention draw. A test about attention or talking overrides them explicitly (`test_chain_talking.py`).

## Windows Print Rule
Always pass test output through the `_safe(text)` helper to strip non-ASCII before `print()` — the Windows terminal cannot encode arrows/em-dashes/etc. Never print raw API content; use `_safe(content[:800])` or `_safe(str(json_result)[:300])`.

## Rules
1. Generate test artifacts in `tmp_path`; never write to `outputs/` from tests.
2. Use shared fixtures from `conftest.py` before creating local ones.
3. Choose the tier honestly: hermetic/mocked tests belong in `free`; anything touching a real DB, network, or paid API must carry the matching tier so it does not run (or bill) by default.
