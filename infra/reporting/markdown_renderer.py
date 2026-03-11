"""Markdown renderer for daily financial reports."""
from __future__ import annotations

import re
from pathlib import Path

from core.domain.reporting import DailyFinancialReport


class MarkdownRenderer:
    """Render the structured report to Markdown."""

    def render(self, report: DailyFinancialReport, output_dir: Path | None = None) -> str:
        latest_price = report.snapshot.latest_price
        latest_sentiment = report.snapshot.latest_sentiment
        prediction = report.snapshot.prediction

        market_rows = [
            ("**Closing Price**", self._fmt_price(latest_price.close if latest_price else None)),
            ("**Daily Change**", self._fmt_pct(latest_price.price_change_pct if latest_price else None)),
            ("**Volume (BTC)**", self._fmt_float(latest_price.volume if latest_price else None, 0)),
            ("**Volatility**", self._fmt_pct(latest_price.volatility if latest_price else None)),
            ("**Buy / Sell Ratio**", self._fmt_float(latest_price.buy_sell_ratio if latest_price else None, 3)),
            ("**Predicted Direction**", prediction.predicted_direction.value if prediction else "Unavailable"),
            ("**Model Confidence**", self._fmt_pct((prediction.confidence * 100) if prediction else None)),
        ]

        sentiment_rows = [
            ("**Politics**", self._fmt_score(latest_sentiment.politics_sentiment if latest_sentiment else None)),
            ("**Federal Reserve**", self._fmt_score(latest_sentiment.fed_sentiment if latest_sentiment else None)),
            ("**Trader / Institutional**", self._fmt_score(latest_sentiment.trader_sentiment if latest_sentiment else None)),
            ("**Bitcoin-Specific**", self._fmt_score(latest_sentiment.bitcoin_sentiment if latest_sentiment else None)),
            ("**Overall**", self._fmt_score(latest_sentiment.overall_sentiment if latest_sentiment else None)),
        ]

        lines = [
            f"# {report.request.symbol} Daily Financial Report",
            "",
            f"> **Report date:** {report.request.report_date.isoformat()}  |  "
            f"**Generated:** {report.generated_at.isoformat()}Z  |  "
            f"**Lookback:** {report.request.lookback_days} days",
            "",
            "---",
            "",
            "## Executive Summary",
            "",
            report.sections["executive_summary"].content,
            "",
            "---",
            "",
            "## Current Market Metrics",
            "",
            "| Metric | Value |",
            "| :--- | ---: |",
        ]
        lines.extend([f"| {label} | {value} |" for label, value in market_rows])
        lines.extend(
            [
                "",
                "---",
                "",
                "## Market Overview",
                "",
                report.sections["market_overview"].content,
                "",
                "---",
                "",
                "## Sentiment Analysis",
                "",
                report.sections["sentiment_summary"].content,
                "",
                "| Sentiment Bucket | Score |",
                "| :--- | ---: |",
            ]
        )
        lines.extend([f"| {label} | {value} |" for label, value in sentiment_rows])
        lines.extend(
            [
                "",
                "---",
                "",
                "## News & Macro Catalysts",
                "",
                report.sections["news_and_macro"].content,
                "",
                "---",
                "",
                "## Prediction Outlook",
                "",
                report.sections["prediction_outlook"].content,
                "",
                "---",
                "",
                "## Feature Drivers",
                "",
                self._format_feature_drivers(report.sections["feature_drivers"].content),
                "",
                "---",
                "",
                "## Risk Matrix",
                "",
                "| Risk Factor | Likelihood | Impact | Monitoring Signal |",
                "| :--- | :---: | :---: | :--- |",
            ]
        )
        for row in report.risk_matrix:
            lines.append(f"| {row.risk} | {row.likelihood} | {row.impact} | {row.monitoring_signal} |")

        lines.extend(
            [
                "",
                "---",
                "",
                "## Scenarios",
                "",
                "| Scenario | Price Target | Probability | Narrative |",
                "| :---: | ---: | :---: | :--- |",
            ]
        )
        for scenario in report.scenarios:
            target = self._fmt_price(scenario.price_target) if scenario.price_target is not None else "N/A"
            lines.append(f"| **{scenario.name}** | {target} | {scenario.probability or 'N/A'} | {scenario.narrative} |")

        lines.extend(["", "---", "", "## Charts", ""])
        for chart in report.charts:
            rel_path = self._chart_rel_path(chart.path, output_dir)
            lines.extend([
                f"### {chart.title}",
                "",
                f"_{chart.description}_",
                "",
                f"![{chart.title}]({rel_path})",
                "",
            ])

        if report.warnings:
            lines.extend(["---", "", "## Data Quality Warnings", ""])
            lines.extend([f"- {warning}" for warning in report.warnings])
            lines.append("")

        lines.extend([
            "---",
            "",
            "## Citations & Sources",
            "",
            "| Source | Title | URL | Relevance Note |",
            "| :--- | :--- | :--- | :--- |",
        ])
        for citation in report.citations:
            src = citation.source or "—"
            lines.append(f"| {src} | {citation.title} | {citation.url} | {citation.note or ''} |")

        lines.append("")
        lines.append("> *For informational purposes only. Not financial advice.*")

        return "\n".join(lines).strip() + "\n"

    def write(self, report: DailyFinancialReport, output_dir: Path, filename: str = "report.md") -> Path:
        output_dir.mkdir(parents=True, exist_ok=True)
        path = output_dir / filename
        path.write_text(self.render(report, output_dir=output_dir), encoding="utf-8")
        return path

    # ── Helpers ───────────────────────────────────────────────────────────────

    @staticmethod
    def _format_feature_drivers(text: str) -> str:
        """Convert (N) prefix lines to a proper markdown numbered list."""
        lines = [line.strip() for line in text.split("\n") if line.strip()]
        out = []
        for line in lines:
            m = re.match(r"^\((\d+)\)\s+", line)
            if m:
                body = line[m.end():]
                out.append(f"{m.group(1)}. {body}")
            else:
                out.append(line)
        return "\n".join(out)

    @staticmethod
    def _chart_rel_path(chart_path: Path, output_dir: Path | None) -> str:
        """Return a relative path for embedding in Markdown."""
        if output_dir is not None:
            try:
                return str(chart_path.relative_to(output_dir)).replace("\\", "/")
            except ValueError:
                pass
        # Fallback: assume chart is in charts/ subdirectory
        if chart_path.parent.name == "charts":
            return f"charts/{chart_path.name}"
        return chart_path.name

    @staticmethod
    def _fmt_price(value: float | None) -> str:
        if value is None:
            return "N/A"
        return f"${value:,.2f}"

    @staticmethod
    def _fmt_float(value: float | None, digits: int = 2) -> str:
        if value is None:
            return "N/A"
        return f"{value:,.{digits}f}"

    @staticmethod
    def _fmt_pct(value: float | None) -> str:
        if value is None:
            return "N/A"
        sign = "+" if value > 0 else ""
        return f"{sign}{value:.2f}%"

    @staticmethod
    def _fmt_score(value: float | None) -> str:
        if value is None:
            return "N/A"
        return f"{value:+.2f}"
