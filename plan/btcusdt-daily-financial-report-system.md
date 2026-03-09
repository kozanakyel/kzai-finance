# BTCUSDT Daily Financial Report System

## Summary
- Build a BTCUSDT-only v1 report workflow that reuses the current price, news, sentiment, and ML pipeline, then adds source-backed analyst narration, charts, Markdown output, and PDF export.
- Deliver the feature as an on-demand CLI flow first; no scheduler and no DB schema changes in v1.
- Store artifacts under `outputs/reports/BTCUSDT/{report_date}/` as `report.md`, `report.pdf`, chart images, and `manifest.json`.

```mermaid
flowchart LR
    CLI[main.py report] --> Chain[DailyReportChain]
    Chain --> Analysis[Existing analysis chain]
    Analysis --> Snapshot[MarketSnapshot]
    Chain --> Research[ReportResearchService]
    Research --> Evidence[EvidenceBundle]
    Snapshot --> Writer[ReportWriterLLMService]
    Evidence --> Writer
    Writer --> Report[DailyFinancialReport]
    Report --> Charts[ChartBuilder]
    Report --> MD[MarkdownRenderer]
    Report --> PDF[PdfRenderer]
    Charts --> PDF
```

```mermaid
classDiagram
    class DailyReportRequest
    class MarketSnapshot
    class EvidenceItem
    class EvidenceBundle
    class DailyFinancialReport
    class ReportAgent
    class ReportResearchService
    class ReportWriterLLMService
    class ChartBuilder
    class MarkdownRenderer
    class PdfRenderer
    DailyReportRequest --> ReportAgent
    ReportAgent --> MarketSnapshot
    ReportAgent --> EvidenceBundle
    ReportAgent --> DailyFinancialReport
    ReportResearchService --> EvidenceBundle
    ReportWriterLLMService --> DailyFinancialReport
    ChartBuilder --> DailyFinancialReport
    MarkdownRenderer --> DailyFinancialReport
    PdfRenderer --> DailyFinancialReport
```

## Desired Architecture
- `ai/chains/daily_report_chain.py` runs the existing analysis pipeline, then hands the result to `ai/agents/report_agent.py`.
- `ai/services/reporting/` owns research and structured report writing.
- `infra/reporting/` owns charts and file renderers.
- `core/domain/reporting.py` is the contract layer for requests, evidence, sections, and output artifacts.

## Functional Coverage
- Executive summary
- Current market metrics
- Sentiment analysis
- Source-backed news and macro context
- ML prediction and confidence
- Best features and explanation
- Bull/base/bear scenarios
- Risk matrix
- Charts and PDF export
