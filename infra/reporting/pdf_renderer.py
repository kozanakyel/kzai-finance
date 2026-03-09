"""PDF renderer for daily financial reports."""
from __future__ import annotations

from html import escape
from pathlib import Path

from core.domain.reporting import DailyFinancialReport


class PdfRenderer:
    """Render the structured report to PDF using reportlab."""

    def write(self, report: DailyFinancialReport, output_dir: Path) -> Path:
        output_dir.mkdir(parents=True, exist_ok=True)
        path = output_dir / "report.pdf"

        doc, styles, elements = self._bootstrap_document(path)
        elements.append(self._paragraph(styles["Title"], f"{report.request.symbol} Daily Financial Report"))
        elements.append(self._paragraph(styles["BodyText"], f"Report date: {report.request.report_date.isoformat()}"))
        elements.append(self._paragraph(styles["BodyText"], f"Generated at: {report.generated_at.isoformat()}Z"))
        elements.append(self._spacer())

        for key in [
            "executive_summary",
            "market_overview",
            "sentiment_summary",
            "news_and_macro",
            "prediction_outlook",
            "feature_drivers",
        ]:
            section = report.sections[key]
            elements.append(self._paragraph(styles["Heading2"], section.title))
            elements.append(self._paragraph(styles["BodyText"], section.content))
            elements.append(self._spacer())

        latest_price = report.snapshot.latest_price
        latest_sentiment = report.snapshot.latest_sentiment
        prediction = report.snapshot.prediction
        market_rows = [
            ["Metric", "Value"],
            ["Closing Price", self._fmt_float(latest_price.close if latest_price else None)],
            ["Daily Change", self._fmt_pct(latest_price.price_change_pct if latest_price else None)],
            ["Volume", self._fmt_float(latest_price.volume if latest_price else None)],
            ["Volatility", self._fmt_pct(latest_price.volatility if latest_price else None)],
            ["Buy/Sell Ratio", self._fmt_float(latest_price.buy_sell_ratio if latest_price else None, digits=3)],
            ["Predicted Direction", prediction.predicted_direction.value if prediction else "Unavailable"],
            ["Model Confidence", self._fmt_pct(prediction.confidence * 100 if prediction else None)],
        ]
        elements.append(self._paragraph(styles["Heading2"], "Current Market Metrics"))
        elements.append(self._table(market_rows))
        elements.append(self._spacer())

        sentiment_rows = [
            ["Sentiment Bucket", "Score"],
            ["Politics", self._fmt_score(latest_sentiment.politics_sentiment if latest_sentiment else None)],
            ["Fed", self._fmt_score(latest_sentiment.fed_sentiment if latest_sentiment else None)],
            ["Trader", self._fmt_score(latest_sentiment.trader_sentiment if latest_sentiment else None)],
            ["Bitcoin", self._fmt_score(latest_sentiment.bitcoin_sentiment if latest_sentiment else None)],
            ["Overall", self._fmt_score(latest_sentiment.overall_sentiment if latest_sentiment else None)],
        ]
        elements.append(self._paragraph(styles["Heading2"], "Latest Sentiment Scores"))
        elements.append(self._table(sentiment_rows))
        elements.append(self._spacer())

        elements.append(self._paragraph(styles["Heading2"], "Risk Matrix"))
        risk_rows = [["Risk", "Likelihood", "Impact", "Monitoring Signal"]]
        for row in report.risk_matrix:
            risk_rows.append([row.risk, row.likelihood, row.impact, row.monitoring_signal])
        elements.append(self._table(risk_rows))
        elements.append(self._spacer())

        elements.append(self._paragraph(styles["Heading2"], "Scenarios"))
        scenario_rows = [["Scenario", "Price Target", "Probability", "Narrative"]]
        for row in report.scenarios:
            scenario_rows.append(
                [
                    row.name,
                    self._fmt_float(row.price_target) if row.price_target is not None else "N/A",
                    row.probability or "N/A",
                    row.narrative,
                ]
            )
        elements.append(self._table(scenario_rows))
        elements.append(self._spacer())

        for chart in report.charts:
            elements.append(self._paragraph(styles["Heading2"], chart.title))
            elements.append(self._paragraph(styles["BodyText"], chart.description))
            elements.append(self._image(chart.path))
            elements.append(self._spacer())

        if report.warnings:
            elements.append(self._paragraph(styles["Heading2"], "Warnings"))
            for warning in report.warnings:
                elements.append(self._paragraph(styles["BodyText"], f"- {warning}"))
            elements.append(self._spacer())

        elements.append(self._paragraph(styles["Heading2"], "Citations"))
        citation_rows = [["Source", "Title", "URL", "Note"]]
        for item in report.citations:
            citation_rows.append([item.source or "Source", item.title, item.url, item.note])
        elements.append(self._table(citation_rows))

        doc.build(elements)
        return path

    def _bootstrap_document(self, path: Path):
        from reportlab.lib.pagesizes import A4
        from reportlab.lib.styles import getSampleStyleSheet
        from reportlab.platypus import SimpleDocTemplate

        doc = SimpleDocTemplate(str(path), pagesize=A4, leftMargin=36, rightMargin=36, topMargin=36, bottomMargin=36)
        styles = getSampleStyleSheet()
        return doc, styles, []

    def _paragraph(self, style, text: str):
        from reportlab.platypus import Paragraph

        safe_text = escape(text).replace("\n", "<br/>")
        return Paragraph(safe_text, style)

    def _spacer(self, height: int = 10):
        from reportlab.platypus import Spacer

        return Spacer(1, height)

    def _table(self, rows: list[list[str]]):
        from reportlab.lib import colors
        from reportlab.platypus import Table, TableStyle

        table = Table(rows, repeatRows=1)
        table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#d9e8f5")),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("PADDING", (0, 0), (-1, -1), 6),
                ]
            )
        )
        return table

    def _image(self, path: Path):
        from reportlab.lib.units import inch
        from reportlab.platypus import Image

        image = Image(str(path))
        image.drawWidth = 6.8 * inch
        image.drawHeight = 3.3 * inch
        return image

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
