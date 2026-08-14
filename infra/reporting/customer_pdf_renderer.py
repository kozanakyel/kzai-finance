"""PDF renderer for the customer behavioral report (plan 011).

Sibling of ``pdf_renderer.py`` (Phase-1 renderer untouched): same navy
institutional styling and Unicode font registration, its own layout. All
chrome strings come from ``customer_glossary.chrome(language)`` so the PDF is
fully localized without any LLM involvement; bias/direction labels stay in
English by the translation preserve-rules (standardized labels).
"""
from __future__ import annotations

from pathlib import Path

from ai.schemas.reporting.customer_narrative import CustomerNarrative
from core.domain.customer_report import CustomerReportBundle
from core.domain.reporting import ChartArtifact
from infra.reporting.customer_glossary import chrome, select_glossary
from infra.reporting.pdf_renderer import _get_unicode_fonts

_BIAS_COLORS = {
    "bullish": "#1E8449",
    "bearish": "#C0392B",
    "neutral": "#666666",
    "UP": "#1E8449",
    "DOWN": "#C0392B",
    "NEUTRAL": "#666666",
}

# (width, height) inches per chart key when embedded.
_IMAGE_SIZES = {
    "price_volume": (6.6, 3.3),
    "pressure_herding": (6.6, 2.75),
    "verdict_strip": (6.6, 1.75),
    "scenarios": (5.8, 2.35),
    "sentiment_dims": (5.8, 2.35),
    "ga_fitness": (5.4, 2.5),
}


class CustomerPdfRenderer:
    """Render bundle + narrative + charts into the customer PDF."""

    def write(
        self,
        bundle: CustomerReportBundle,
        narrative: CustomerNarrative,
        charts: list[ChartArtifact],
        output_dir: Path,
        filename: str = "report_en.pdf",
    ) -> Path:
        output_dir.mkdir(parents=True, exist_ok=True)
        path = output_dir / filename
        ui = chrome(narrative.language)
        chart_map = {c.key: c for c in charts}

        doc = self._bootstrap_document(bundle, ui, path)
        styles = self._build_styles()
        el: list = []

        # ── Title + verdict chips ─────────────────────────────────────────────
        el.append(self._para(styles["ReportTitle"], f"{bundle.symbol} — {ui['report_title']}"))
        el.append(self._para(styles["MetaText"], ui["subtitle"]))
        el.append(self._para(
            styles["MetaText"],
            f"{bundle.report_date.isoformat()}  ·  {ui['generated_from']}: "
            + ", ".join(filter(None, [
                str(bundle.simulation_run.run_id)[:8] if bundle.simulation_run else None,
                str(bundle.engine_run.run_id)[:8] if bundle.engine_run else None,
            ])),
        ))
        el.append(self._spacer(8))
        el.append(self._verdict_chips(bundle, ui, styles))
        el.append(self._spacer(6))
        if narrative.fallback:
            el.append(self._para(styles["Warning"], ui["fallback_note"]))
            el.append(self._spacer(4))

        # ── Executive summary ────────────────────────────────────────────────
        el.append(self._heading(styles, ui["sec_executive"]))
        el.append(self._para(styles["BodyText"], narrative.executive_summary or ui["not_available"]))

        # ── Market overview ──────────────────────────────────────────────────
        el.append(self._heading(styles, ui["sec_market"]))
        el.append(self._para(styles["BodyText"], narrative.market_reading or ui["not_available"]))
        self._embed(el, chart_map, "price_volume")
        self._embed(el, chart_map, "sentiment_dims")

        # ── Behavioral simulation (MM + GT are the centerpiece) ──────────────
        el.append(self._heading(styles, ui["sec_simulation"]))
        el.append(self._para(styles["BodyText"], narrative.simulation_reading or ui["not_available"]))
        run = bundle.simulation_run
        if run is not None:
            payload = run.payload or {}
            el.append(self._kv_table(styles, ui, [
                ("Bias (short / medium)", f"{run.final_short_term_bias} / {run.final_medium_term_bias}"),
                ("Confidence", self._fmt(run.final_confidence)),
                ("Buy / sell / hold", f"{self._fmt(run.total_buy_pressure)} / {self._fmt(run.total_sell_pressure)} / {self._fmt(run.total_hold_percentage)}"),
                ("Dominant emotion", run.dominant_emotion),
                ("Herding (intensity / direction)", f"{self._fmt(run.herding_intensity)} / {self._fmt(run.herding_direction)}"),
                ("Capital-weighted herding", self._fmt(run.capital_weighted_herding)),
            ]))
            el.append(self._spacer(6))

            mm = payload.get("market_maker") or {}
            el.append(self._subheading(styles, ui["sec_market_maker"]))
            el.append(self._kv_table(styles, ui, [
                ("Bias (short / long)", f"{mm.get('short_term_bias', 'n/a')} / {mm.get('long_term_bias', 'n/a')}"),
                ("Preferred strategy", mm.get("preferred_strategy") or "n/a"),
                ("Liquidity-hunt zone", mm.get("liquidity_hunt_zone") or "n/a"),
                ("Crowded side", mm.get("crowded_side") or "n/a"),
                ("Utility score", self._fmt(mm.get("utility_score"))),
                ("Risk to strategy", mm.get("risk_to_strategy") or "n/a"),
            ]))
            el.append(self._spacer(6))

            gt = payload.get("game_theory") or {}
            el.append(self._subheading(styles, ui["sec_game_theory"]))
            el.append(self._kv_table(styles, ui, [
                ("Trap type / probability", f"{gt.get('trap_type', 'n/a')} / {self._fmt(gt.get('trap_probability'))}"),
                ("Dominant group", gt.get("dominant_group") or "n/a"),
                ("Payoff summary", gt.get("payoff_summary") or "n/a"),
                ("Strategic interpretation", gt.get("strategic_interpretation") or "n/a"),
                ("Medium-term risk", gt.get("medium_term_risk") or "n/a"),
            ]))
        else:
            el.append(self._para(styles["Warning"], ui["not_available"]))
        self._embed(el, chart_map, "pressure_herding")
        self._embed(el, chart_map, "verdict_strip")

        # ── Scenarios ────────────────────────────────────────────────────────
        el.append(self._heading(styles, ui["sec_scenarios"]))
        scenarios = ((run.payload or {}).get("scenarios") or {}).get("scenarios") if run else None
        if scenarios:
            rows = [["Scenario", "Prob.", "Target %", "Catalyst", "Invalidation"]]
            for s in scenarios[:4]:
                rows.append([
                    str(s.get("scenario_type", "?")).upper(),
                    self._fmt(s.get("probability")),
                    self._fmt(s.get("price_target_pct")),
                    s.get("key_catalyst", ""),
                    s.get("invalidation_condition", ""),
                ])
            el.append(self._grid_table(styles, rows, [58, 40, 52, 175, 175]))
        else:
            el.append(self._para(styles["Warning"], ui["not_available"]))
        self._embed(el, chart_map, "scenarios")

        # ── Numeric engine ───────────────────────────────────────────────────
        el.append(self._heading(styles, ui["sec_engine"]))
        el.append(self._para(styles["BodyText"], narrative.engine_reading or ui["not_available"]))
        eng = bundle.engine_run
        if eng is not None:
            payload = eng.payload or {}
            short = payload.get("short") or {}
            medium = payload.get("medium") or {}
            el.append(self._kv_table(styles, ui, [
                ("Direction (short / medium)", f"{short.get('direction', eng.final_short_term_bias)} / {medium.get('direction', eng.final_medium_term_bias)}"),
                ("Agreement", f"{self._fmt(short.get('confidence', eng.final_confidence))} of {short.get('n_replications', payload.get('replications', '?'))} replications"),
                ("Buy / sell / hold fractions", f"{self._fmt(eng.total_buy_pressure)} / {self._fmt(eng.total_sell_pressure)} / {self._fmt(eng.total_hold_percentage)}"),
                ("Dominant state", eng.dominant_emotion),
                ("θ source", payload.get("theta_source", "unknown")),
            ]))

        # ── GA calibration ───────────────────────────────────────────────────
        el.append(self._heading(styles, ui["sec_calibration"]))
        cal = bundle.calibration
        if cal is not None:
            el.append(self._kv_table(styles, ui, [
                ("Verdict / date", f"{cal.verdict} / {cal.calibration_date.isoformat()}"),
                ("Fitness in-sample (calibrated / default)", f"{self._fmt(cal.best_fitness, 4)} / {self._fmt(cal.default_fitness, 4)}"),
                ("Fitness holdout (calibrated / default)", f"{self._fmt(cal.calibrated_oos_fitness, 4)} / {self._fmt(cal.default_oos_fitness, 4)}"),
                ("Window / holdout closes", f"{cal.window} / {cal.holdout}"),
            ]))
        else:
            el.append(self._para(styles["Warning"], ui["not_available"]))
        self._embed(el, chart_map, "ga_fitness")

        # ── Track record ─────────────────────────────────────────────────────
        el.append(self._heading(styles, ui["sec_track"]))
        any_track = False
        for label, track in (
            (ui["verdict_llm"], bundle.llm_track_record),
            (ui["verdict_engine"], bundle.engine_track_record),
        ):
            if track is None:
                continue
            any_track = True
            el.append(self._subheading(styles, f"{label} — {', '.join(track.engine_versions) or 'n/a'}"))
            excluded = (
                f"{track.n_runs_excluded_by_engine} / {track.n_runs_superseded} / "
                f"{track.n_skipped_no_realized_price}"
            )
            el.append(self._kv_table(styles, ui, [
                (ui["track_hit"], self._fmt(track.hit_rate, 3)),
                (ui["track_directional"], f"{self._fmt(track.directional_hit_rate, 3)} (n={track.n_directional})"),
                (ui["track_days"], f"{track.n_evaluated} (of {track.n_runs_available} runs)"),
                (ui["track_baseline_xgb"], f"{self._fmt(track.baselines.xgboost, 3)} (n={track.baselines.xgboost_n})"),
                (ui["track_baseline_up"], self._fmt(track.baselines.always_up, 3)),
                (ui["track_baseline_persistence"], f"{self._fmt(track.baselines.persistence, 3)} (n={track.baselines.persistence_n})"),
                (ui["track_excluded"], excluded),
            ]))
            if not track.is_statistically_credible:
                el.append(self._para(styles["Warning"], ui["small_sample"]))
            el.append(self._spacer(4))
        if not any_track:
            el.append(self._para(styles["Warning"], ui["not_available"]))

        # ── Observations / monitoring / risk ─────────────────────────────────
        if narrative.observations:
            el.append(self._heading(styles, ui["sec_observations"]))
            for item in narrative.observations:
                el.append(self._para(styles["BodyText"], f"• {item}"))
        if narrative.recommendations:
            el.append(self._heading(styles, ui["sec_recommendations"]))
            for item in narrative.recommendations:
                el.append(self._para(styles["BodyText"], f"• {item}"))
        el.append(self._heading(styles, ui["sec_risk"]))
        risk_parts = [narrative.risk_note]
        if run is not None:
            payload = run.payload or {}
            if payload.get("invalidation_condition"):
                risk_parts.append(f"Invalidation: {payload['invalidation_condition']}")
            if payload.get("risk_warning"):
                risk_parts.append(payload["risk_warning"])
        el.append(self._para(styles["BodyText"], " ".join(p for p in risk_parts if p) or ui["not_available"]))

        # ── Glossary (only terms that appear) ────────────────────────────────
        texts = [
            narrative.executive_summary, narrative.market_reading,
            narrative.simulation_reading, narrative.engine_reading,
            narrative.risk_note, " ".join(narrative.observations),
            " ".join(narrative.recommendations),
            "genetic algorithm calibration" if cal is not None else "",
            "herding replication agreement baseline" if (run or eng) else "",
            "trap liquidity crowded" if run is not None else "",
        ]
        entries = select_glossary(texts, narrative.language)
        if entries:
            el.append(self._heading(styles, ui["sec_glossary"]))
            for title, definition in entries:
                el.append(self._para(styles["GlossaryTerm"], title))
                el.append(self._para(styles["GlossaryDef"], definition))

        doc.build(el)
        return path

    # ── Document / styles ─────────────────────────────────────────────────────

    def _bootstrap_document(self, bundle: CustomerReportBundle, ui: dict, path: Path):
        from reportlab.lib.pagesizes import A4
        from reportlab.platypus import BaseDocTemplate, Frame, PageTemplate

        left = right = 54
        top = 72
        bottom = 54
        doc = BaseDocTemplate(
            str(path), pagesize=A4,
            leftMargin=left, rightMargin=right, topMargin=top, bottomMargin=bottom,
        )
        frame = Frame(doc.leftMargin, doc.bottomMargin, doc.width, doc.height, id="main")
        symbol = bundle.symbol
        report_date = bundle.report_date.isoformat()
        disclaimer = ui["disclaimer"]
        title = ui["report_title"]

        def _header_footer(canvas, doc):
            body, bold = _get_unicode_fonts()
            canvas.saveState()
            canvas.setFillColorRGB(0.04, 0.14, 0.26)
            canvas.rect(0, A4[1] - 42, A4[0], 42, fill=1, stroke=0)
            canvas.setFont(bold, 9)
            canvas.setFillColorRGB(1, 1, 1)
            canvas.drawString(left, A4[1] - 27, f"{symbol} · {title} — {report_date}")
            canvas.setFont(body, 8)
            canvas.drawRightString(A4[0] - right, A4[1] - 27, f"{doc.page}")
            canvas.setStrokeColorRGB(0.75, 0.75, 0.75)
            canvas.setLineWidth(0.5)
            canvas.line(left, 36, A4[0] - right, 36)
            canvas.setFont(body, 7)
            canvas.setFillColorRGB(0.5, 0.5, 0.5)
            canvas.drawString(left, 24, disclaimer)
            canvas.restoreState()

        doc.addPageTemplates([PageTemplate(id="main", frames=[frame], onPage=_header_footer)])
        return doc

    def _build_styles(self) -> dict:
        from reportlab.lib import colors
        from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet

        body_font, bold_font = _get_unicode_fonts()
        base = getSampleStyleSheet()

        def style(name, parent, **kw):
            return ParagraphStyle(name, parent=base[parent], **kw)

        return {
            "ReportTitle": style("ReportTitle", "Title", fontName=bold_font, fontSize=19, leading=25,
                                 textColor=colors.HexColor("#0A2342"), spaceAfter=2, alignment=0),
            "SectionHeading": style("SectionHeading", "Heading2", fontName=bold_font, fontSize=12, leading=17,
                                    textColor=colors.HexColor("#1B4F72"), spaceBefore=14, spaceAfter=5),
            "SubHeading": style("SubHeading", "Heading3", fontName=bold_font, fontSize=10, leading=14,
                                textColor=colors.HexColor("#0A2342"), spaceBefore=8, spaceAfter=3),
            "BodyText": style("CBodyText", "BodyText", fontName=body_font, fontSize=9.5, leading=15,
                              textColor=colors.HexColor("#1A1A2E"), spaceAfter=4),
            "MetaText": style("CMetaText", "BodyText", fontName=body_font, fontSize=8.5, leading=12,
                              textColor=colors.HexColor("#666666"), spaceAfter=2),
            "Warning": style("CWarning", "BodyText", fontName=body_font, fontSize=8.5, leading=13,
                             textColor=colors.HexColor("#7D3C00"), spaceAfter=3),
            "TableHeader": style("CTableHeader", "BodyText", fontName=bold_font, fontSize=8.5, leading=12,
                                 textColor=colors.white),
            "TableCell": style("CTableCell", "BodyText", fontName=body_font, fontSize=8.5, leading=12,
                               textColor=colors.HexColor("#1A1A2E")),
            "Chip": style("Chip", "BodyText", fontName=bold_font, fontSize=9.5, leading=13,
                          textColor=colors.white, alignment=1),
            "ChipLabel": style("ChipLabel", "BodyText", fontName=body_font, fontSize=7.5, leading=10,
                               textColor=colors.HexColor("#666666"), alignment=1),
            "GlossaryTerm": style("GlossaryTerm", "BodyText", fontName=bold_font, fontSize=8.5, leading=12,
                                  textColor=colors.HexColor("#0A2342"), spaceBefore=5, spaceAfter=1),
            "GlossaryDef": style("GlossaryDef", "BodyText", fontName=body_font, fontSize=8, leading=11.5,
                                 textColor=colors.HexColor("#444444"), spaceAfter=3),
        }

    # ── Element helpers ───────────────────────────────────────────────────────

    @staticmethod
    def _fmt(value, digits: int = 2) -> str:
        if value is None:
            return "n/a"
        if isinstance(value, (int, float)):
            return f"{float(value):.{digits}f}"
        return str(value)

    def _para(self, style, text: str):
        from reportlab.platypus import Paragraph

        return Paragraph(str(text), style)

    def _spacer(self, height: int):
        from reportlab.platypus import Spacer

        return Spacer(1, height)

    def _heading(self, styles: dict, text: str):
        return self._para(styles["SectionHeading"], text)

    def _subheading(self, styles: dict, text: str):
        return self._para(styles["SubHeading"], text)

    def _verdict_chips(self, bundle: CustomerReportBundle, ui: dict, styles: dict):
        from reportlab.lib import colors
        from reportlab.platypus import Table, TableStyle

        chips: list[tuple[str, str, str]] = []  # (label, value, color)
        run = bundle.simulation_run
        if run is not None:
            chips.append((ui["verdict_llm"], f"{run.final_short_term_bias} · {self._fmt(run.final_confidence)}",
                          _BIAS_COLORS.get(run.final_short_term_bias, "#666666")))
            if run.ml_prediction is not None:
                chips.append((ui["verdict_ml"], f"{run.ml_prediction} · {self._fmt(run.ml_confidence)}",
                              _BIAS_COLORS.get(run.ml_prediction, "#666666")))
        eng = bundle.engine_run
        if eng is not None:
            short = (eng.payload or {}).get("short") or {}
            direction = short.get("direction", eng.final_short_term_bias)
            chips.append((ui["verdict_engine"], f"{direction} · {self._fmt(short.get('confidence', eng.final_confidence))}",
                          _BIAS_COLORS.get(direction, "#666666")))
        if not chips:
            return self._para(styles["Warning"], ui["not_available"])

        value_row = [self._para(styles["Chip"], value) for _, value, _ in chips]
        label_row = [self._para(styles["ChipLabel"], label) for label, _, _ in chips]
        width = 500 / len(chips) - 8
        table = Table([value_row, label_row], colWidths=[width] * len(chips), hAlign="LEFT")
        cmds = [
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("TOPPADDING", (0, 0), (-1, 0), 6),
            ("BOTTOMPADDING", (0, 0), (-1, 0), 6),
            ("TOPPADDING", (0, 1), (-1, 1), 2),
        ]
        for idx, (_, _, color) in enumerate(chips):
            cmds.append(("BACKGROUND", (idx, 0), (idx, 0), colors.HexColor(color)))
        table.setStyle(TableStyle(cmds))
        return table

    def _kv_table(self, styles: dict, ui: dict, pairs: list[tuple[str, str]]):
        from reportlab.lib import colors
        from reportlab.platypus import Paragraph, Table, TableStyle

        rows = [[Paragraph(ui["col_metric"], styles["TableHeader"]),
                 Paragraph(ui["col_value"], styles["TableHeader"])]]
        for key, value in pairs:
            rows.append([Paragraph(str(key), styles["TableCell"]),
                         Paragraph(str(value), styles["TableCell"])])
        table = Table(rows, colWidths=[185, 315], repeatRows=1, hAlign="LEFT")
        table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1B4F72")),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F2F6FA")]),
            ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#C8D6E0")),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("TOPPADDING", (0, 0), (-1, -1), 5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ("LEFTPADDING", (0, 0), (-1, -1), 7),
            ("RIGHTPADDING", (0, 0), (-1, -1), 7),
        ]))
        return table

    def _grid_table(self, styles: dict, rows: list[list[str]], col_widths: list[int]):
        from reportlab.lib import colors
        from reportlab.platypus import Paragraph, Table, TableStyle

        wrapped = []
        for r_idx, row in enumerate(rows):
            style = styles["TableHeader"] if r_idx == 0 else styles["TableCell"]
            wrapped.append([Paragraph(str(c), style) for c in row])
        table = Table(wrapped, colWidths=col_widths, repeatRows=1, hAlign="LEFT")
        table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1B4F72")),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F2F6FA")]),
            ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#C8D6E0")),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("TOPPADDING", (0, 0), (-1, -1), 5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ("LEFTPADDING", (0, 0), (-1, -1), 7),
            ("RIGHTPADDING", (0, 0), (-1, -1), 7),
        ]))
        return table

    def _embed(self, el: list, chart_map: dict, key: str) -> None:
        artifact = chart_map.get(key)
        if artifact is None or not Path(artifact.path).exists():
            return
        from reportlab.lib.units import inch
        from reportlab.platypus import Image

        width, height = _IMAGE_SIZES.get(key, (6.0, 3.0))
        el.append(self._spacer(6))
        el.append(Image(str(artifact.path), width=width * inch, height=height * inch))
        el.append(self._spacer(6))
