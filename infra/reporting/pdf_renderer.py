"""PDF renderer for daily financial reports — professional institutional style."""
from __future__ import annotations

import re
from pathlib import Path

from core.domain.reporting import DailyFinancialReport

# ── Unicode TrueType font registration (required for non-Latin characters e.g. Turkish) ──

_FONT_CACHE: tuple[str, str] | None = None


def _get_unicode_fonts() -> tuple[str, str]:
    """Register a TrueType Unicode font and return (regular_name, bold_name).

    Falls back to ("Helvetica", "Helvetica-Bold") if no TTF is found.
    Arial is preferred — available on all Windows machines.
    """
    global _FONT_CACHE
    if _FONT_CACHE is not None:
        return _FONT_CACHE

    import os
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont

    candidates = [
        ("UniArial", "C:/Windows/Fonts/arial.ttf", "UniArial-Bold", "C:/Windows/Fonts/arialbd.ttf"),
        ("UniArial", "C:\\Windows\\Fonts\\arial.ttf", "UniArial-Bold", "C:\\Windows\\Fonts\\arialbd.ttf"),
        ("UniSans", "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
         "UniSans-Bold", "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf"),
        ("UniSans", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
         "UniSans-Bold", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"),
    ]

    for reg, reg_path, bold, bold_path in candidates:
        if not os.path.exists(reg_path):
            continue
        try:
            pdfmetrics.registerFont(TTFont(reg, reg_path))
            has_bold = False
            if os.path.exists(bold_path):
                try:
                    pdfmetrics.registerFont(TTFont(bold, bold_path))
                    has_bold = True
                except Exception:
                    pass
            _FONT_CACHE = (reg, bold if has_bold else reg)
            return _FONT_CACHE
        except Exception:
            continue

    _FONT_CACHE = ("Helvetica", "Helvetica-Bold")
    return _FONT_CACHE


# ── Column widths per table type (points, must sum to ~500 for A4 with 54pt margins) ──
_COL_WIDTHS = {
    "market_metrics": [165, 335],
    "sentiment":      [165, 335],
    "risk_matrix":    [145, 72, 72, 211],
    "scenarios":      [62,  90, 72, 276],
    "citations":      [80, 140, 175, 105],
}

_RISK_COLORS = {
    "High":   "#C0392B",
    "Medium": "#D35400",
    "Low":    "#1E8449",
}

_SCENARIO_COLORS = {
    "Bull": "#1E8449",
    "Base": "#555555",
    "Bear": "#C0392B",
}

_IMAGE_SIZES = {
    "price_volume":       (6.4, 3.8),
    "sentiment_trend":    (6.4, 3.2),
    "feature_importance": (6.0, 3.8),
    "rsi_indicator":      (6.4, 2.5),
    "scenario_outlook":   (5.5, 2.8),
}


class PdfRenderer:
    """Render the structured report to PDF using reportlab with professional styling."""

    def write(self, report: DailyFinancialReport, output_dir: Path, filename: str = "report.pdf") -> Path:
        output_dir.mkdir(parents=True, exist_ok=True)
        path = output_dir / filename

        doc = self._bootstrap_document(
            path,
            symbol=report.request.symbol,
            report_date=report.request.report_date.isoformat(),
        )
        styles = self._build_styles()
        elements: list = []

        # ── Title block ────────────────────────────────────────────────────────
        elements.append(self._para(styles["ReportTitle"], f"{report.request.symbol} Daily Financial Report"))
        elements.append(self._spacer(6))
        elements.append(self._para(styles["MetaText"], f"Report date: {report.request.report_date.isoformat()}"))
        elements.append(self._para(styles["MetaText"], f"Generated: {report.generated_at.isoformat()}Z  |  Lookback: {report.request.lookback_days} days"))
        elements.append(self._spacer(14))

        # ── Narrative sections ─────────────────────────────────────────────────
        section_order = [
            "executive_summary",
            "market_overview",
            "sentiment_summary",
            "news_and_macro",
            "prediction_outlook",
            "feature_drivers",
        ]
        for key in section_order:
            section = report.sections.get(key)
            if section:
                elements.append(self._section_heading(styles, section.title))
                if key == "feature_drivers":
                    elements.extend(self._feature_drivers_list(styles, section.content))
                else:
                    elements.append(self._para(styles["BodyText"], section.content))
                elements.append(self._spacer(10))

        # ── Market Metrics table ───────────────────────────────────────────────
        latest_price = report.snapshot.latest_price
        prediction = report.snapshot.prediction
        latest_sentiment = report.snapshot.latest_sentiment

        elements.append(self._section_heading(styles, "Current Market Metrics"))
        market_rows = [
            ["Metric", "Value"],
            ["Closing Price", self._fmt_price(latest_price.close if latest_price else None)],
            ["Daily Change", self._fmt_pct(latest_price.price_change_pct if latest_price else None)],
            ["Volume (BTC)", self._fmt_float(latest_price.volume if latest_price else None, 0)],
            ["Volatility", self._fmt_pct(latest_price.volatility if latest_price else None)],
            ["Buy / Sell Ratio", self._fmt_float(latest_price.buy_sell_ratio if latest_price else None, 3)],
            ["Predicted Direction", prediction.predicted_direction.value if prediction else "Unavailable"],
            ["Model Confidence", self._fmt_pct(prediction.confidence * 100 if prediction else None)],
        ]
        elements.append(self._table(market_rows, col_key="market_metrics", styles=styles))
        elements.append(self._spacer(10))

        # ── Sentiment Scores table ─────────────────────────────────────────────
        elements.append(self._section_heading(styles, "Latest Sentiment Scores"))
        sentiment_rows = [
            ["Sentiment Bucket", "Score"],
            ["Politics", self._fmt_score(latest_sentiment.politics_sentiment if latest_sentiment else None)],
            ["Federal Reserve", self._fmt_score(latest_sentiment.fed_sentiment if latest_sentiment else None)],
            ["Trader / Institutional", self._fmt_score(latest_sentiment.trader_sentiment if latest_sentiment else None)],
            ["Bitcoin-Specific", self._fmt_score(latest_sentiment.bitcoin_sentiment if latest_sentiment else None)],
            ["Overall", self._fmt_score(latest_sentiment.overall_sentiment if latest_sentiment else None)],
        ]
        elements.append(self._table(sentiment_rows, col_key="sentiment", styles=styles))
        elements.append(self._spacer(10))

        # ── Risk Matrix ────────────────────────────────────────────────────────
        elements.append(self._section_heading(styles, "Risk Matrix"))
        risk_rows = [["Risk Factor", "Likelihood", "Impact", "Monitoring Signal"]]
        for row in report.risk_matrix:
            risk_rows.append([row.risk, row.likelihood, row.impact, row.monitoring_signal])
        elements.append(self._risk_table(risk_rows, styles=styles))
        elements.append(self._spacer(10))

        # ── Scenarios ─────────────────────────────────────────────────────────
        elements.append(self._section_heading(styles, "Scenarios"))
        scenario_rows = [["Scenario", "Price Target", "Probability", "Narrative"]]
        for row in report.scenarios:
            tgt = self._fmt_price(row.price_target) if row.price_target is not None else "N/A"
            scenario_rows.append([row.name, tgt, row.probability or "N/A", row.narrative])
        elements.append(self._scenario_table(scenario_rows, styles=styles, scenarios=report.scenarios))
        elements.append(self._spacer(10))

        # ── Charts ─────────────────────────────────────────────────────────────
        elements.append(self._section_heading(styles, "Charts"))
        for chart in report.charts:
            elements.append(self._para(styles["ChartTitle"], chart.title))
            elements.append(self._para(styles["Caption"], chart.description))
            elements.append(self._image(chart.path, chart.key))
            elements.append(self._spacer(12))

        # ── Warnings ──────────────────────────────────────────────────────────
        if report.warnings:
            elements.append(self._section_heading(styles, "Data Quality Warnings"))
            for warning in report.warnings:
                elements.append(self._para(styles["Warning"], f"\u2022 {warning}"))
            elements.append(self._spacer(8))

        # ── Citations ─────────────────────────────────────────────────────────
        elements.append(self._section_heading(styles, "Citations & Sources"))
        citation_rows = [["Source", "Title", "URL", "Relevance Note"]]
        for item in report.citations:
            citation_rows.append([item.source or "—", item.title, item.url, item.note or ""])
        elements.append(self._table(citation_rows, col_key="citations", styles=styles))

        doc.build(elements)
        return path

    # ── Document bootstrap ────────────────────────────────────────────────────

    def _bootstrap_document(self, path: Path, symbol: str, report_date: str):
        from reportlab.lib.pagesizes import A4
        from reportlab.platypus import BaseDocTemplate, Frame, PageTemplate

        left = right = 54
        top = 72
        bottom = 54

        doc = BaseDocTemplate(
            str(path),
            pagesize=A4,
            leftMargin=left,
            rightMargin=right,
            topMargin=top,
            bottomMargin=bottom,
        )

        frame = Frame(
            doc.leftMargin,
            doc.bottomMargin,
            doc.width,
            doc.height,
            id="main",
        )

        def _header_footer(canvas, doc):
            from reportlab.lib.pagesizes import A4
            _body, _bold = _get_unicode_fonts()
            canvas.saveState()
            # Header bar
            canvas.setFillColorRGB(0.04, 0.14, 0.26)  # #0A2342
            canvas.rect(0, A4[1] - 42, A4[0], 42, fill=1, stroke=0)
            canvas.setFont(_bold, 9)
            canvas.setFillColorRGB(1, 1, 1)
            canvas.drawString(left, A4[1] - 27, f"{symbol} Daily Financial Report  —  {report_date}")
            canvas.setFont(_body, 8)
            canvas.drawRightString(A4[0] - right, A4[1] - 27, f"Page {doc.page}")
            # Footer line
            canvas.setStrokeColorRGB(0.75, 0.75, 0.75)
            canvas.setLineWidth(0.5)
            canvas.line(left, 36, A4[0] - right, 36)
            canvas.setFont(_body, 7)
            canvas.setFillColorRGB(0.5, 0.5, 0.5)
            canvas.drawString(left, 24, "For informational purposes only. Not financial advice.")
            canvas.restoreState()

        template = PageTemplate(id="main", frames=[frame], onPage=_header_footer)
        doc.addPageTemplates([template])
        return doc

    # ── Style definitions ─────────────────────────────────────────────────────

    def _build_styles(self) -> dict:
        from reportlab.lib import colors
        from reportlab.lib.enums import TA_CENTER, TA_LEFT
        from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet

        body_font, bold_font = _get_unicode_fonts()
        base = getSampleStyleSheet()
        return {
            "ReportTitle": ParagraphStyle(
                "ReportTitle",
                parent=base["Title"],
                fontName=bold_font,
                fontSize=20,
                leading=26,
                textColor=colors.HexColor("#0A2342"),
                spaceAfter=4,
            ),
            "SectionHeading": ParagraphStyle(
                "SectionHeading",
                parent=base["Heading2"],
                fontName=bold_font,
                fontSize=12,
                leading=17,
                textColor=colors.HexColor("#1B4F72"),
                spaceBefore=14,
                spaceAfter=5,
                borderPad=0,
            ),
            "BodyText": ParagraphStyle(
                "BodyText",
                parent=base["BodyText"],
                fontName=body_font,
                fontSize=9.5,
                leading=15,
                textColor=colors.HexColor("#1A1A2E"),
                spaceAfter=4,
            ),
            "Caption": ParagraphStyle(
                "Caption",
                parent=base["BodyText"],
                fontName=body_font,
                fontSize=8.5,
                leading=13,
                textColor=colors.HexColor("#555555"),
                spaceAfter=4,
            ),
            "ChartTitle": ParagraphStyle(
                "ChartTitle",
                parent=base["Heading3"],
                fontName=bold_font,
                fontSize=10.5,
                leading=15,
                textColor=colors.HexColor("#1B4F72"),
                spaceAfter=3,
                spaceBefore=8,
            ),
            "MetaText": ParagraphStyle(
                "MetaText",
                parent=base["BodyText"],
                fontName=body_font,
                fontSize=8.5,
                leading=12,
                textColor=colors.HexColor("#666666"),
                spaceAfter=2,
            ),
            "Warning": ParagraphStyle(
                "Warning",
                parent=base["BodyText"],
                fontName=body_font,
                fontSize=8.5,
                leading=13,
                textColor=colors.HexColor("#7D3C00"),
                spaceAfter=3,
            ),
            "TableHeader": ParagraphStyle(
                "TableHeader",
                parent=base["BodyText"],
                fontName=bold_font,
                fontSize=8.5,
                leading=12,
                textColor=colors.white,
            ),
            "TableCell": ParagraphStyle(
                "TableCell",
                parent=base["BodyText"],
                fontName=body_font,
                fontSize=8.5,
                leading=12,
                textColor=colors.HexColor("#1A1A2E"),
            ),
        }

    # ── Table builders ────────────────────────────────────────────────────────

    def _table(self, rows: list[list[str]], col_key: str, styles: dict):
        from reportlab.lib import colors
        from reportlab.platypus import Paragraph, Table, TableStyle

        col_widths = _COL_WIDTHS.get(col_key)
        wrapped = []
        for r_idx, row in enumerate(rows):
            wrapped_row = []
            for cell in row:
                s = styles["TableHeader"] if r_idx == 0 else styles["TableCell"]
                wrapped_row.append(Paragraph(str(cell), s))
            wrapped.append(wrapped_row)

        table = Table(wrapped, colWidths=col_widths, repeatRows=1)
        table.setStyle(
            TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1B4F72")),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F2F6FA")]),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#C8D6E0")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                ("LEFTPADDING", (0, 0), (-1, -1), 7),
                ("RIGHTPADDING", (0, 0), (-1, -1), 7),
            ])
        )
        return table

    def _risk_table(self, rows: list[list[str]], styles: dict):
        from reportlab.lib import colors
        from reportlab.platypus import Paragraph, Table, TableStyle

        col_widths = _COL_WIDTHS["risk_matrix"]
        style_cmds = [
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1B4F72")),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F2F6FA")]),
            ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#C8D6E0")),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("TOPPADDING", (0, 0), (-1, -1), 5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ("LEFTPADDING", (0, 0), (-1, -1), 7),
            ("RIGHTPADDING", (0, 0), (-1, -1), 7),
        ]

        wrapped = []
        for r_idx, row in enumerate(rows):
            if r_idx == 0:
                wrapped.append([Paragraph(str(c), styles["TableHeader"]) for c in row])
            else:
                # Color-code likelihood and impact columns (1 and 2)
                cells = []
                for c_idx, cell in enumerate(row):
                    if c_idx in (1, 2) and cell in _RISK_COLORS:
                        risk_style = ParagraphStyle_from_existing(styles["TableCell"], _RISK_COLORS[cell])
                        cells.append(Paragraph(str(cell), risk_style))
                    else:
                        cells.append(Paragraph(str(cell), styles["TableCell"]))
                wrapped.append(cells)

        table = Table(wrapped, colWidths=col_widths, repeatRows=1)
        table.setStyle(TableStyle(style_cmds))
        return table

    def _scenario_table(self, rows: list[list[str]], styles: dict, scenarios):
        from reportlab.lib import colors
        from reportlab.platypus import Paragraph, Table, TableStyle

        col_widths = _COL_WIDTHS["scenarios"]
        wrapped = []
        scenario_map = {s.name: s for s in scenarios}

        for r_idx, row in enumerate(rows):
            if r_idx == 0:
                wrapped.append([Paragraph(str(c), styles["TableHeader"]) for c in row])
            else:
                name = row[0]
                sc_color = _SCENARIO_COLORS.get(name, "#333333")
                name_style = ParagraphStyle_from_existing(styles["TableCell"], sc_color, bold=True)
                cells = [Paragraph(str(row[0]), name_style)]
                cells += [Paragraph(str(c), styles["TableCell"]) for c in row[1:]]
                wrapped.append(cells)

        table = Table(wrapped, colWidths=col_widths, repeatRows=1)
        table.setStyle(
            TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1B4F72")),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F2F6FA")]),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#C8D6E0")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                ("LEFTPADDING", (0, 0), (-1, -1), 7),
                ("RIGHTPADDING", (0, 0), (-1, -1), 7),
            ])
        )
        return table

    # ── Feature drivers list ──────────────────────────────────────────────────

    def _feature_drivers_list(self, styles: dict, text: str) -> list:
        """Render (N) prefix lines as a ReportLab numbered ListFlowable."""
        from reportlab.platypus import ListFlowable, ListItem
        lines = [line.strip() for line in text.split("\n") if line.strip()]
        items = []
        for line in lines:
            m = re.match(r"^\((\d+)\)\s+", line)
            body = line[m.end():] if m else line
            items.append(ListItem(self._para(styles["BodyText"], body), value=len(items) + 1, leftIndent=20))
        if not items:
            return [self._para(styles["BodyText"], text)]
        return [ListFlowable(items, bulletType="1", leftIndent=12, bulletFontSize=9.5, start=1)]

    # ── Element helpers ───────────────────────────────────────────────────────

    def _section_heading(self, styles: dict, text: str):
        return self._para(styles["SectionHeading"], text)

    def _para(self, style, text: str):
        from html import escape
        from reportlab.platypus import Paragraph
        safe = escape(str(text)).replace("\n", "<br/>")
        return Paragraph(safe, style)

    def _spacer(self, height: int = 10):
        from reportlab.platypus import Spacer
        return Spacer(1, height)

    def _image(self, path: Path, key: str = ""):
        from reportlab.lib.units import inch
        from reportlab.platypus import Image
        w_in, h_in = _IMAGE_SIZES.get(key, (6.4, 3.5))
        img = Image(str(path))
        img.drawWidth = w_in * inch
        img.drawHeight = h_in * inch
        return img

    # ── Formatters ────────────────────────────────────────────────────────────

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


# ── Module-level helper (used by table builders) ──────────────────────────────

def ParagraphStyle_from_existing(base_style, hex_color: str, bold: bool = False):
    from reportlab.lib import colors
    from reportlab.lib.styles import ParagraphStyle
    _, bold_font = _get_unicode_fonts()
    font = bold_font if bold else base_style.fontName
    return ParagraphStyle(
        f"_dynamic_{hex_color}",
        parent=base_style,
        textColor=colors.HexColor(hex_color),
        fontName=font,
    )
