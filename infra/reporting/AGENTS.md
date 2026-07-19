# Infra Reporting Guide

## Scope
Report artifact renderers (chart builder, Markdown renderer, PDF renderer). Called exclusively by `ReportAgent`; they consume `DailyFinancialReport` domain objects and write files under `outputs/reports/{SYMBOL}/{DATE}/`.

## Rules
1. **All renderer classes are stateless** — construct fresh or reuse freely; no shared mutable state.
2. **Accept only `DailyFinancialReport` domain objects** — never raw dicts or ORM models.
3. **`ChartBuilder` imports matplotlib lazily** (inside `_load_pyplot()`) so the module doesn't fail at import time when matplotlib is absent.
4. **The PDF renderer's Windows TrueType font path is a preference, not a requirement** — Helvetica fallback is acceptable on other platforms. Keep the fallback.
5. **Renderers make no DB or LLM calls** — they are pure in-memory → file transformations.
6. **`manifest.json` is written by `ReportAgent`, not by renderers** — renderers only return the paths they wrote.
