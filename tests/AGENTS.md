# Test Guide

## Style
- Prefer async pytest functions (`async def test_*`).
- Keep tests function-based; no class-based test organization.
- **Real-data by default for `db` / `network` / `cost` tiers** (real Supabase, real APIs) — these
  catch divergence between mock and prod. **Hermetic `free`-tier tests MAY mock at the service level**
  (`AsyncMock` on `*Service.execute`) so the fast feedback loop costs nothing — this is how the
  simulation unit/integration tests run. Never mock *inside* a `db`/`network`/`cost` test.

## Cost tiers (how to run without spending money)
Every test is auto-classified in `conftest.py` into one tier. A bare `pytest` runs **only `free`**:

| Command | Runs | Cost |
| :-- | :-- | :-- |
| `pytest` | `free` only — pure/mocked, offline, deterministic | $0 |
| `pytest --run-db` | + real Supabase DB tests | $0 (needs DB) |
| `pytest --run-net` | + free external APIs needing internet (Binance/yfinance/ccxt) | $0 (needs net) |
| `pytest --run-cost` | + **PAID** LLM / scraper / embedding tests | **real money** |
| `pytest --run-all` | everything | **real money** |

Classification (see `_resource_tier` in `conftest.py`):
- **cost** — filename `*_real.py`, anything under `agent_tests/`, `test_crypto_analysis_chain.py`, `test_vector_repository.py` (embeddings).
- **db** — anything under `db_tests/` (except pure `test_symbols.py`), `test_db_logging_output.py`.
- **network** — `test_binance_service.py` and the live provider tests (binance/ccxt/yfinance/price_agent).
- **free** — everything else (simulation, schemas, ML, models, mocked service tests).

To force a tier, add `pytestmark = pytest.mark.cost` (or `db`/`network`) at the top of the file — an
explicit marker always wins over the path heuristic. To make a non-cost tier run by default, add it
to `_DEFAULT_ON` in `conftest.py`.

## Test Directory Map
- `agent_tests/` — end-to-end agent tests (PriceAgent, NewsAgent, SentimentAgent, ReportAgent)
- `chains/` — full chain integration tests (`crypto_analysis_chain`, `daily_report_chain`)
- `service_tests/` — report pipeline service tests (research, writer, translation)
- `integration_tests/` — DB, LLM adapter, and external API integration tests
- `unit_tests/` — pure logic: ML pipeline, feature engineering, renderers

## Fixtures (`conftest.py`)
```python
real_store                    # DataStore connected to real Supabase DB
db_session                    # AsyncSession with NullPool (no connection leaks)
price_repo(db_session)        # PriceRepository
news_repo(db_session)         # NewsRepository
sentiment_repo(db_session)    # SentimentRepository
vector_repo(db_session)       # VectorStoreRepository
```

## Configuration (`pytest.ini`)
- `asyncio_mode = auto` — no `@pytest.mark.asyncio` needed
- `testpaths = tests`
- `-s` flag — stdout visible during runs

## Windows Print Rule
Always use `_safe(text)` helper to strip non-ASCII before `print()` in test output. Never print raw API content; use `_safe(content[:800])` or `_safe(str(json_result)[:300])`.

## Rules
1. Generate test artifacts in `tmp_path`; never write to `outputs/` from tests.
2. Use shared fixtures from `conftest.py` before creating local ones.
3. Do not mock DB or LLM calls — real-data tests catch divergence between mock and prod behavior.
