"""Agent that turns analysis outputs into filesystem report artifacts."""

from __future__ import annotations

import json
from collections import OrderedDict
from pathlib import Path

from langsmith import traceable

from ai.prompts.crypto.report_writer_prompt import build_report_writer_prompt
from ai.schemas.reporting.daily_report_response import DailyReportResponse
from ai.services.reporting.report_research_service import ReportResearchService
from ai.services.reporting.report_writer_llm_service import ReportWriterLLMService
from core.config.settings import settings
from core.domain.reporting import (
    CitationEntry,
    DailyFinancialReport,
    DailyReportRequest,
    EvidenceBundle,
    MarketSnapshot,
    ReportSection,
    RiskMatrixItem,
    ScenarioItem,
)
from infra.libs.logger import get_logger
from infra.reporting.chart_builder import ChartBuilder
from infra.reporting.markdown_renderer import MarkdownRenderer
from infra.reporting.pdf_renderer import PdfRenderer
from utils.symbols import symbol_to_asset

logger = get_logger("ai.agents.report")


class ReportAgent:
    """Generate a full daily financial report from an analysis result."""

    def __init__(
        self,
        report_research_service: ReportResearchService | None = None,
        report_writer_service: ReportWriterLLMService | None = None,
        chart_builder: ChartBuilder | None = None,
        markdown_renderer: MarkdownRenderer | None = None,
        pdf_renderer: PdfRenderer | None = None,
    ) -> None:
        self.report_research_service = (
            report_research_service or ReportResearchService()
        )
        self.report_writer_service = report_writer_service or ReportWriterLLMService()
        self.chart_builder = chart_builder or ChartBuilder()
        self.markdown_renderer = markdown_renderer or MarkdownRenderer()
        self.pdf_renderer = pdf_renderer or PdfRenderer()

    @traceable(
        run_type="chain",
        name="report_agent",
        tags=["report_agent"],
        metadata={"version": "1.0"},
    )
    async def create_report(
        self, request: DailyReportRequest, analysis_result: dict
    ) -> DailyFinancialReport:
        snapshot = self.build_market_snapshot(request, analysis_result)
        output_dir = self._resolve_output_dir(request)
        output_dir.mkdir(parents=True, exist_ok=True)

        evidence = await self.report_research_service.execute(
            prompt=json.dumps(
                {
                    "symbol": snapshot.symbol,
                    "asset": snapshot.asset,
                    "report_date": snapshot.report_date.isoformat(),
                    "latest_close": (
                        snapshot.latest_price.close if snapshot.latest_price else None
                    ),
                    "max_sources": request.max_sources,
                },
                ensure_ascii=False,
            )
        )

        warnings = self._dedupe_warnings(snapshot.warnings + evidence.warnings)
        llm_response: DailyReportResponse | None = None
        try:
            llm_response = await self.report_writer_service.execute(
                prompt=build_report_writer_prompt(snapshot, evidence)
            )
        except Exception as exc:
            warnings.append(
                f"Report narration fell back to deterministic summaries: {exc}"
            )
            logger.warning({"message": "report_writer_fallback", "error": str(exc)})

        sections = self._build_sections(snapshot, evidence, llm_response)
        risk_matrix = self._build_risk_matrix(snapshot, llm_response)
        scenarios = self._build_scenarios(snapshot, llm_response)
        citations = self._build_citations(evidence, llm_response)

        report = DailyFinancialReport(
            request=request,
            snapshot=snapshot,
            evidence=evidence,
            sections=sections,
            risk_matrix=risk_matrix,
            scenarios=scenarios,
            citations=citations,
            warnings=self._dedupe_warnings(warnings),
        )

        report.charts = self.chart_builder.build(report, output_dir)
        if "md" in request.formats:
            report.markdown_path = self.markdown_renderer.write(report, output_dir)
        if "pdf" in request.formats:
            report.pdf_path = self.pdf_renderer.write(report, output_dir)
        report.manifest_path = self._write_manifest(report, output_dir)
        logger.info({"message": "create_report_done", "response": f"sections={len(report.sections)}, citations={len(report.citations)}", "ai_service": "ReportAgent"})
        return report

    @staticmethod
    def build_market_snapshot(
        request: DailyReportRequest, analysis_result: dict
    ) -> MarketSnapshot:
        prices = analysis_result.get("prices", []) or []
        news = analysis_result.get("news", []) or []
        sentiments = analysis_result.get("sentiments", []) or []
        features = analysis_result.get("features", []) or []
        prediction = analysis_result.get("prediction")

        warnings = list(analysis_result.get("warnings", []) or [])
        if len(prices) < request.lookback_days:
            warnings.append(
                f"Price history is incomplete: expected {request.lookback_days} rows, got {len(prices)}."
            )
        if not news:
            warnings.append(
                "No news items were available for the requested report window."
            )
        if not sentiments:
            warnings.append(
                "No sentiment rows were available for the requested report window."
            )
        elif len(sentiments) < min(7, request.lookback_days):
            warnings.append(
                "Sentiment history is shorter than the intended 7-day analysis window."
            )
        if prediction is not None and prediction.confidence <= 0:
            warnings.append(prediction.explanation)

        return MarketSnapshot(
            symbol=request.symbol,
            asset=symbol_to_asset(request.symbol),
            report_date=request.report_date,
            lookback_days=request.lookback_days,
            prices=prices,
            news=news,
            sentiments=sentiments,
            features=features,
            prediction=prediction,
            latest_price=prices[-1] if prices else None,
            previous_price=prices[-2] if len(prices) > 1 else None,
            latest_sentiment=sentiments[-1] if sentiments else None,
            latest_features=features[-1] if features else None,
            warnings=ReportAgent._dedupe_warnings(warnings),
        )

    def _resolve_output_dir(self, request: DailyReportRequest) -> Path:
        root = Path(request.output_dir or settings.report_output_dir)
        return root / request.symbol / request.report_date.isoformat()

    def _build_sections(
        self,
        snapshot: MarketSnapshot,
        evidence: EvidenceBundle,
        llm_response: DailyReportResponse | None,
    ) -> dict[str, ReportSection]:
        if llm_response is None:
            return self._fallback_sections(snapshot, evidence)
        return {
            "executive_summary": ReportSection(
                key="executive_summary",
                title="Executive Summary",
                content=llm_response.executive_summary,
            ),
            "market_overview": ReportSection(
                key="market_overview",
                title="Market Overview",
                content=llm_response.market_overview,
            ),
            "sentiment_summary": ReportSection(
                key="sentiment_summary",
                title="Sentiment Analysis",
                content=llm_response.sentiment_summary,
            ),
            "news_and_macro": ReportSection(
                key="news_and_macro",
                title="News and Macro",
                content=llm_response.news_and_macro,
            ),
            "prediction_outlook": ReportSection(
                key="prediction_outlook",
                title="Prediction Outlook",
                content=llm_response.prediction_outlook,
            ),
            "feature_drivers": ReportSection(
                key="feature_drivers",
                title="Feature Drivers",
                content=llm_response.feature_drivers,
            ),
        }

    def _build_risk_matrix(
        self,
        snapshot: MarketSnapshot,
        llm_response: DailyReportResponse | None,
    ) -> list[RiskMatrixItem]:
        if llm_response and llm_response.risk_matrix:
            return [
                RiskMatrixItem(
                    risk=item.risk,
                    likelihood=item.likelihood,
                    impact=item.impact,
                    monitoring_signal=item.monitoring_signal,
                )
                for item in llm_response.risk_matrix
            ]
        return [
            RiskMatrixItem(
                risk="Macro risk repricing",
                likelihood="Medium",
                impact="High",
                monitoring_signal="Fed rhetoric, Treasury yields, and USD strength.",
            ),
            RiskMatrixItem(
                risk="Crypto-specific regulatory headline shock",
                likelihood="Medium",
                impact="Medium",
                monitoring_signal="ETF, exchange, and regulatory headlines in the evidence set.",
            ),
            RiskMatrixItem(
                risk="Model reliability deterioration",
                likelihood=(
                    "High"
                    if snapshot.prediction and snapshot.prediction.confidence <= 0
                    else "Medium"
                ),
                impact="Medium",
                monitoring_signal="Low confidence, sparse labels, or short sentiment history.",
            ),
        ]

    def _build_scenarios(
        self,
        snapshot: MarketSnapshot,
        llm_response: DailyReportResponse | None,
    ) -> list[ScenarioItem]:
        if llm_response and llm_response.scenarios:
            return [
                ScenarioItem(
                    name=item.name,
                    price_target=item.price_target,
                    probability=item.probability,
                    narrative=item.narrative,
                )
                for item in llm_response.scenarios
            ]

        latest_price = snapshot.latest_price.close if snapshot.latest_price else None
        volatility = snapshot.latest_price.volatility if snapshot.latest_price else 0.0
        if latest_price is None:
            return [
                ScenarioItem(
                    name="Base",
                    narrative="Price scenario unavailable because no latest close was produced.",
                    probability="N/A",
                ),
            ]
        move = latest_price * max(volatility, 1.0) / 100
        return [
            ScenarioItem(
                name="Bull",
                price_target=latest_price + move,
                probability="30%",
                narrative="Continuation higher if risk sentiment improves and flow stays constructive.",
            ),
            ScenarioItem(
                name="Base",
                price_target=latest_price,
                probability="45%",
                narrative="Range-bound trade while macro catalysts stay mixed.",
            ),
            ScenarioItem(
                name="Bear",
                price_target=max(latest_price - move, 0.0),
                probability="25%",
                narrative="Downside move if macro pressure or negative crypto headlines dominate.",
            ),
        ]

    def _build_citations(
        self,
        evidence: EvidenceBundle,
        llm_response: DailyReportResponse | None,
    ) -> list[CitationEntry]:
        evidence_by_url = {item.url: item for item in evidence.items}
        selected: list[CitationEntry] = []
        if llm_response and llm_response.citations:
            for item in llm_response.citations:
                source = evidence_by_url.get(item.url)
                selected.append(
                    CitationEntry(
                        url=item.url,
                        title=item.title or (source.title if source else item.url),
                        note=item.note or (source.summary if source else ""),
                        source=source.source if source else "",
                    )
                )
        else:
            selected = [
                CitationEntry(
                    url=item.url,
                    title=item.title,
                    note=item.summary or item.snippet,
                    source=item.source,
                )
                for item in evidence.items[: min(5, len(evidence.items))]
            ]

        deduped: OrderedDict[str, CitationEntry] = OrderedDict()
        for item in selected:
            deduped.setdefault(item.url, item)
        return list(deduped.values())

    def _fallback_sections(
        self, snapshot: MarketSnapshot, evidence: EvidenceBundle
    ) -> dict[str, ReportSection]:
        latest_price = snapshot.latest_price
        latest_sentiment = snapshot.latest_sentiment
        prediction = snapshot.prediction
        top_features = []
        if prediction is not None:
            top_features = sorted(
                prediction.feature_importance.items(),
                key=lambda item: item[1],
                reverse=True,
            )[:3]
        evidence_titles = (
            ", ".join(item.title for item in evidence.items[:3])
            or "No cited headlines were available."
        )
        executive = f"{snapshot.symbol} daily report generated from the internal pipeline with fallback deterministic narration."
        if latest_price is not None:
            executive = (
                f"{snapshot.symbol} closed at {latest_price.close:,.2f} on {snapshot.report_date.isoformat()} "
                f"with daily change of {latest_price.price_change_pct:+.2f}%."
            )
        market = (
            "Market overview is limited because price history is incomplete."
            if latest_price is None
            else (
                f"Observed market state reflects {snapshot.lookback_days}-day price history, "
                f"latest volume of {latest_price.volume:,.0f}, and volatility of {latest_price.volatility:.2f}%."
            )
        )
        sentiment = (
            "Sentiment data was unavailable."
            if latest_sentiment is None
            else (
                f"Latest overall sentiment was {latest_sentiment.overall_sentiment:+.2f}, "
                f"with {snapshot.asset}-specific sentiment at {latest_sentiment.bitcoin_sentiment:+.2f} "
                f"and Fed sentiment at {latest_sentiment.fed_sentiment:+.2f}."
            )
        )
        prediction_text = (
            "Prediction output was unavailable."
            if prediction is None
            else (
                f"Model outlook: {prediction.predicted_direction.value} with confidence {prediction.confidence:.1%}. "
                f"{prediction.explanation}"
            )
        )
        feature_text = (
            "Feature importance was unavailable."
            if not top_features
            else (
                "Most important model inputs were "
                + ", ".join(
                    f"{name} ({importance:.3f})" for name, importance in top_features
                )
                + "."
            )
        )
        return {
            "executive_summary": ReportSection(
                key="executive_summary", title="Executive Summary", content=executive
            ),
            "market_overview": ReportSection(
                key="market_overview", title="Market Overview", content=market
            ),
            "sentiment_summary": ReportSection(
                key="sentiment_summary", title="Sentiment Analysis", content=sentiment
            ),
            "news_and_macro": ReportSection(
                key="news_and_macro",
                title="News and Macro",
                content=f"Lead evidence observed: {evidence_titles}",
            ),
            "prediction_outlook": ReportSection(
                key="prediction_outlook",
                title="Prediction Outlook",
                content=prediction_text,
            ),
            "feature_drivers": ReportSection(
                key="feature_drivers", title="Feature Drivers", content=feature_text
            ),
        }

    def _write_manifest(self, report: DailyFinancialReport, output_dir: Path) -> Path:
        path = output_dir / "manifest.json"
        payload = {
            "symbol": report.request.symbol,
            "report_date": report.request.report_date.isoformat(),
            "generated_at": report.generated_at.isoformat() + "Z",
            "formats": report.request.formats,
            "artifacts": {
                "markdown": report.markdown_path.name if report.markdown_path else None,
                "pdf": report.pdf_path.name if report.pdf_path else None,
                "charts": [f"charts/{item.path.name}" for item in report.charts],
            },
            "warnings": report.warnings,
            "citation_count": len(report.citations),
        }
        path.write_text(
            json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8"
        )
        return path

    @staticmethod
    def _dedupe_warnings(items: list[str]) -> list[str]:
        deduped: OrderedDict[str, None] = OrderedDict()
        for item in items:
            cleaned = item.strip()
            if cleaned:
                deduped.setdefault(cleaned, None)
        return list(deduped.keys())
