"""Markdown renderer for daily financial reports."""
from __future__ import annotations

from pathlib import Path

from core.domain.reporting import DailyFinancialReport


class MarkdownRenderer:
    """Render the structured report to Markdown."""

    def render(self, report: DailyFinancialReport) -> str:
        latest_price = report.snapshot.latest_price
        latest_sentiment = report.snapshot.latest_sentiment
        prediction = report.snapshot.prediction

        market_rows = [
            ("Closing Price", self._fmt_float(latest_price.close if latest_price else None)),
            ("Daily Change", self._fmt_pct(latest_price.price_change_pct if latest_price else None)),
            ("Volume", self._fmt_float(latest_price.volume if latest_price else None)),
            ("Volatility", self._fmt_pct(latest_price.volatility if latest_price else None)),
            ("Buy/Sell Ratio", self._fmt_float(latest_price.buy_sell_ratio if latest_price else None, digits=3)),
            ("Predicted Direction", prediction.predicted_direction.value if prediction else "Unavailable"),
            ("Model Confidence", self._fmt_pct((prediction.confidence * 100) if prediction else None)),
        ]

        sentiment_rows = [
            ("Politics", self._fmt_score(latest_sentiment.politics_sentiment if latest_sentiment else None)),
            ("Fed", self._fmt_score(latest_sentiment.fed_sentiment if latest_sentiment else None)),
            ("Trader", self._fmt_score(latest_sentiment.trader_sentiment if latest_sentiment else None)),
            ("Bitcoin", self._fmt_score(latest_sentiment.bitcoin_sentiment if latest_sentiment else None)),
            ("Overall", self._fmt_score(latest_sentiment.overall_sentiment if latest_sentiment else None)),
        ]

        lines = [
            f"# {report.request.symbol} Daily Financial Report",
            "",
            f"- Report date: {report.request.report_date.isoformat()}",
            f"- Generated at: {report.generated_at.isoformat()}Z",
            f"- Lookback window: {report.request.lookback_days} days",
            "",
            "## Executive Summary",
            "",
            report.sections["executive_summary"].content,
            "",
            "## Current Market Metrics",
            "",
            "| Metric | Value |",
            "| --- | --- |",
        ]
        lines.extend([f"| {label} | {value} |" for label, value in market_rows])
        lines.extend(
            [
                "",
                "## Market Overview",
                "",
                report.sections["market_overview"].content,
                "",
                "## Sentiment Analysis",
                "",
                report.sections["sentiment_summary"].content,
                "",
                "| Sentiment Bucket | Score |",
                "| --- | --- |",
            ]
        )
        lines.extend([f"| {label} | {value} |" for label, value in sentiment_rows])
        lines.extend(
            [
                "",
                "## News and Macro",
                "",
                report.sections["news_and_macro"].content,
                "",
                "## Prediction Outlook",
                "",
                report.sections["prediction_outlook"].content,
                "",
                "## Feature Drivers",
                "",
                report.sections["feature_drivers"].content,
                "",
                "## Risk Matrix",
                "",
                "| Risk | Likelihood | Impact | Monitoring Signal |",
                "| --- | --- | --- | --- |",
            ]
        )
        for row in report.risk_matrix:
            lines.append(f"| {row.risk} | {row.likelihood} | {row.impact} | {row.monitoring_signal} |")

        lines.extend(
            [
                "",
                "## Scenarios",
                "",
                "| Scenario | Price Target | Probability | Narrative |",
                "| --- | --- | --- | --- |",
            ]
        )
        for scenario in report.scenarios:
            target = self._fmt_float(scenario.price_target) if scenario.price_target is not None else "N/A"
            lines.append(f"| {scenario.name} | {target} | {scenario.probability or 'N/A'} | {scenario.narrative} |")

        lines.extend(["", "## Charts", ""])
        for chart in report.charts:
            rel_path = chart.path.name if chart.path.parent.name != "charts" else f"charts/{chart.path.name}"
            lines.extend([f"### {chart.title}", "", chart.description, "", f"![{chart.title}]({rel_path})", ""])

        if report.warnings:
            lines.extend(["## Warnings", ""])
            lines.extend([f"- {warning}" for warning in report.warnings])
            lines.append("")

        lines.extend(["## Citations", "", "| Source | Title | URL | Note |", "| --- | --- | --- | --- |"])
        for citation in report.citations:
            lines.append(f"| {citation.source or 'Source'} | {citation.title} | {citation.url} | {citation.note or ''} |")

        return "\n".join(lines).strip() + "\n"

    def write(self, report: DailyFinancialReport, output_dir: Path) -> Path:
        output_dir.mkdir(parents=True, exist_ok=True)
        path = output_dir / "report.md"
        path.write_text(self.render(report), encoding="utf-8")
        return path

    @staticmethod
    def _fmt_float(value: float | None, digits: int = 2) -> str:
        if value is None:
            return "N/A"
        return f"{value:,.{digits}f}"

    @staticmethod
    def _fmt_pct(value: float | None) -> str:
        if value is None:
            return "N/A"
        return f"{value:.2f}%"

    @staticmethod
    def _fmt_score(value: float | None) -> str:
        if value is None:
            return "N/A"
        return f"{value:+.2f}"
