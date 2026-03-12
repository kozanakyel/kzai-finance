# Infra Layer Guide

## Scope
DB persistence, LLM adapters, external API clients, report renderers, and file artifacts. May import from `core/` only.

## Subdirectories
- `db/` — SQLAlchemy ORM models, repositories, UoW, DataStore facade, session, mappers
- `llm/` — OpenAI, Perplexity, Groq, vector store adapters (all implement `IChatCompletionModel`)
- `services/` — Binance, Tavily, BrightData, BrightData YouTube, VectorDB clients
- `reporting/` — ChartBuilder, MarkdownRenderer, PdfRenderer (all consume `DailyFinancialReport`)
- `libs/logger.py` — shared logger factory (`get_logger`)

## Rules
1. Agents use `DataStore` (facade), not `SqlAlchemyUnitOfWork` directly.
2. **Never hold a UoW context open during an LLM call** — close it before the LLM request.
3. All DB writes use `ON CONFLICT DO UPDATE` (upsert); never plain `INSERT`.
4. `BinanceService` is sync — always call via `asyncio.to_thread()`; do not await it directly.
5. Do not add proxy-handling to `BinanceService`; it must use a direct connection.
6. Provider-specific behavior stays isolated here — keep business logic in `core/` or `ai/`.
7. Renderers in `infra/reporting/` accept only `DailyFinancialReport` domain objects; never raw dicts or ORM models.
