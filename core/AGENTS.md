# Core Layer Guide

## Scope
Domain models, interfaces, enums, exceptions, and app settings — the single source of truth for the data shapes flowing through the pipeline. Zero external dependencies; no DB, no LLM, no I/O.

## Rules
1. **Pure Pydantic `BaseModel` only.** Never import SQLAlchemy, httpx, or any I/O library into this layer.
2. **Zero upward dependencies.** Never import from `ai/` or `infra/`. This layer is the base of the dependency graph.
3. **`.env` is read only via the `settings` singleton** (`core/config/settings.py`). Never scatter `os.getenv` calls elsewhere.
4. **`DailySentiment` scores default to `0.0` on purpose** — a neutral baseline, not a missing-data bug. Do not "fix" it.
5. **`DailyFeatures.next_day_direction` is `None` for the most recent row** — there is no future label yet. `FeatureEngineer.to_numpy()` filters these rows out; downstream code must tolerate the `None`.
6. **`MarketSnapshot.price_change_from_previous_close` is a `@property`** — compute it on read, never store or duplicate it.
7. **`DailyFinancialReport` is the single output contract** for the whole pipeline; downstream renderers accept only this type.
8. **Symbol normalization lives in `DailyReportRequest._normalize_symbol`** (strip + uppercase). Don't re-normalize elsewhere.
9. **Define domain models here first.** Any feature that changes system shape starts with a model in `core/domain/`, then wires into `ai/` and `infra/`.
