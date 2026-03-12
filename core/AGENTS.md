# Core Layer Guide

## Scope
Domain models, interfaces, enums, exceptions, and app settings. Zero external dependencies.

## Files
- `config/settings.py` — `Settings` (Pydantic BaseSettings); loaded from `.env`; singleton via `settings` export
- `domain/entities.py` — `DailyPrice`, `NewsItem`, `DailySentiment`, `DailyFeatures`, `PredictionResult`, `PriceDirection`
- `domain/reporting.py` — report pipeline models: `DailyReportRequest`, `MarketSnapshot`, `EvidenceBundle`, `DailyFinancialReport`, etc.
- `domain/repositories.py` — abstract interfaces: `IPriceRepository`, `INewsRepository`, `ISentimentRepository`, `IDataStore`
- `domain/unit_of_work.py` — `IUnitOfWork` abstract base
- `domain/vector_record.py` — `VectorRecord`, `QueryVectorRecord`
- `enums/domain_enums.py` — `PriceDirection`, `SentimentBucket`, `ReportSection`, etc.
- `enums/ai_model_enums.py` — `OpenAIModelEnums`, `PerplexityModelEnums`, `GroqModelEnums`
- `exceptions/errors.py` — `NotFoundError`, `AlreadyExistsError`, `ValidationError`, `ExternalAPIError`
- `interfaces/` — `AbstractRepository[T]`, `IVectorRepository`, `IChatCompletionModel`
- `llm/interfaces.py` — `IChatCompletionModel` contract for all LLM adapters
- `llm/enums.py` — LLM model string constants
- `services/` — thin `PriceService`, `NewsService`, `SentimentService` wrappers over repositories

## Rules
1. All domain models are Pydantic `BaseModel`. Never import or use SQLAlchemy here.
2. Never import from `ai/` or `infra/` — this layer has zero upward dependencies.
3. Read `.env` only via `settings` singleton from `core/config/settings.py`; never `os.getenv` scattered elsewhere.
4. `DailySentiment` scores default to `0.0` (intentional neutral baseline, not a missing-data bug).
5. `DailyFeatures.next_day_direction` is `None` for the most recent row (no future label yet).
6. New features touching system shape: define domain model here first, then wire in `ai/` and `infra/`.
