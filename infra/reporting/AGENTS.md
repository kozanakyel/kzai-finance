# Infra Reporting Guide

## Scope
Report artifact renderers. Called exclusively by `ReportAgent`. Consume `DailyFinancialReport` domain objects.

## Files
- `chart_builder.py` — `ChartBuilder`; generates 3–4 PNG charts (price+volume, sentiment timeline, feature importance, RSI) into `output_dir/charts/`; returns `list[ChartArtifact]`
- `markdown_renderer.py` — `MarkdownRenderer`; `render()` → Markdown string; `write()` saves to `output_dir/report.md`; includes tables for metrics, sentiment, risk matrix, scenarios, citations
- `pdf_renderer.py` — `PdfRenderer`; `write()` generates institutional-style PDF via reportlab (navy theme); auto-discovers TrueType fonts (Arial on Windows); falls back to Helvetica

## Output Directory Structure
```
outputs/reports/{SYMBOL}/{YYYY-MM-DD}/
├── report.md
├── report.pdf
├── report_tr.md          # translation variant (if requested)
├── charts/
│   ├── price_volume.png
│   ├── sentiment.png
│   ├── feature_importance.png
│   └── rsi.png
└── manifest.json
```

## Rules
1. All three classes are stateless — construct fresh or reuse freely; no shared mutable state.
2. Accept only `DailyFinancialReport` domain objects — never raw dicts or ORM models.
3. `ChartBuilder` imports matplotlib lazily inside `_load_pyplot()` to avoid import-time failures if matplotlib is absent.
4. PDF font path `C:/Windows/Fonts/arial.ttf` is Windows-specific; Helvetica fallback is acceptable on other platforms.
5. Renderers do not make DB or LLM calls — they are pure in-memory → file transformations.
6. `manifest.json` is written by `ReportAgent`, not by renderers; renderers only return paths.
