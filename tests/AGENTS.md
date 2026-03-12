# Test Guide

## Style
- Prefer async pytest functions (`async def test_*`).
- Use real data (real Supabase DB, real APIs) — no mocks. See project memory for rationale.
- Keep tests function-based; no class-based test organization.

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
