# KZAI Finance

Layered crypto market pipeline using `ai/`, `core/`, and `infra/` packages.

## Architecture
- `core/`: domain entities, repository/UoW contracts, LLM interfaces, shared settings.
- `infra/`: Binance/OpenAI/Perplexity services and PostgreSQL persistence (SQLAlchemy async + UoW repositories).
- `ai/`: agents (price/news/sentiment) and ML pipeline (feature engineering + trainer).

## Database
- Runtime DB is PostgreSQL (Supabase-compatible) from `SUPABASE_CONNECTION_STRING`.
- Migrations are managed with Alembic (`alembic/`).

## Setup
1. Install dependencies:
```bash
python -m pip install -r requirements.txt
```
2. Configure `.env`:
```bash
OPENAI_API_KEY=...
PERPLEXITY_API_KEY=...
BINANCE_API_KEY=...
BINANCE_SECRET_KEY=...
SUPABASE_CONNECTION_STRING=postgresql://...
```

## Run Migrations
```bash
alembic upgrade head
```

## Run Pipeline
```bash
python main.py --symbol BTCUSDT --days 7
```

## Tests
```bash
python -m pytest
```
