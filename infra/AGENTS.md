# Infra Layer Guide

## Scope
DB persistence, LLM adapters, external API clients, report renderers, and file artifacts. May import from `core/` only — never from `ai/`.

## Rules
1. **Agents and chains use `DataStore` (the facade), not `SqlAlchemyUnitOfWork` directly.**
2. **Never hold a UoW context open during an LLM call** — close it before the LLM request, so a DB connection never idles across network latency.
3. **All DB writes are upserts** (`ON CONFLICT DO UPDATE`), never plain `INSERT`.
4. **`BinanceService` is sync** — always call it via `asyncio.to_thread()`; never `await` it directly.
5. **Do not add proxy handling to `BinanceService`** — it must use a direct connection (proxy env vars are stripped).
6. **Provider-specific behavior stays isolated in `infra/`** — keep business logic in `core/` or `ai/`.
7. **`infra/reporting/` no longer exists** (removed 2026-09-18 with the six-archetype chain). Rendering happens in the Streamlit app and, from plan 016 stage 3, the read-only API — both over `app/services.py`.

Sub-guides: `infra/db`, `infra/services`, `infra/services/providers`, `infra/llm`.
