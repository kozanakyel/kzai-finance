"""PDF renderer for the weekly evaluation report (plan 013).

Subclasses ``CustomerPdfRenderer`` for the navy institutional styling and the
table helpers; its own layout: week header, verdict-quality chips, the
day-by-day scoring table, week-scoped short/medium evaluation with baselines,
and the expert review prose. English only (the weekly review is EN canonical).
Rendering is pure reportlab — $0, no LLM.
"""
from __future__ import annotations

from pathlib import Path

from ai.schemas.reporting.weekly_review import WeeklyReview
from core.domain.evaluation import MIN_CREDIBLE_SAMPLE, TrackRecordReport, WeeklyDigest
from infra.reporting.customer_glossary import chrome
from infra.reporting.customer_pdf_renderer import _BIAS_COLORS, CustomerPdfRenderer
from infra.reporting.pdf_renderer import _get_unicode_fonts


class WeeklyPdfRenderer(CustomerPdfRenderer):
    """Render digest + review into the weekly PDF."""

    def write_weekly(
        self,
        digest: WeeklyDigest,
        review: WeeklyReview | None,
        output_dir: Path,
        facts: dict | None = None,
        filename: str | None = None,
    ) -> Path:
        """Behavioral content first — it IS the product; the scoreboard follows.

        ``facts`` is the ``weekly_review_facts()`` dict ($0 to compute); it
        feeds the per-day market-maker / game-theorist calls table and the
        next-week scenario grid. Without it those tables are simply omitted.
        """
        output_dir.mkdir(parents=True, exist_ok=True)
        path = output_dir / (filename or f"week_{digest.week_end}.pdf")
        ui = chrome("en")

        doc = self._bootstrap_weekly_document(digest, ui, path)
        styles = self._build_styles()
        el: list = []

        # ── Title + chips ────────────────────────────────────────────────────
        el.append(self._para(styles["ReportTitle"], f"{digest.symbol} — Weekly Behavioral Review"))
        el.append(self._para(
            styles["MetaText"],
            f"Week {digest.week_start.isoformat()} → {digest.week_end.isoformat()}  ·  "
            f"engine {digest.engine_version or 'n/a'}",
        ))
        el.append(self._spacer(8))
        el.append(self._week_chips(digest, styles, ui))
        el.append(self._spacer(6))
        if digest.n_missed_days:
            el.append(self._para(
                styles["Warning"],
                f"{digest.n_missed_days} of 7 calendar day(s) have no stored run — the "
                f"no-backfill policy means those days are permanently unscored.",
            ))
            el.append(self._spacer(4))

        if review is not None:
            if review.fallback:
                el.append(self._para(
                    styles["Warning"],
                    "Narrative service unavailable — deterministic template prose; "
                    "all figures come from the digest.",
                ))
                el.append(self._spacer(4))
            el.append(self._para(styles["SubHeading"], review.headline))
            el.append(self._spacer(4))

        # ── 1. The behavioral week — the product leads ───────────────────────
        if review is not None:
            el.append(self._heading(styles, "The behavioral story"))
            el.append(self._para(styles["BodyText"], review.behavioral_story or ui["not_available"]))

        fact_days = (facts or {}).get("days") or []
        if any(d.get("trap_type") or d.get("crowded_side") for d in fact_days):
            el.append(self._heading(styles, "The week's calls — market maker & game theorist"))
            rows = [["Date", "Trap call", "Prob.", "Crowded side", "Liquidity-hunt zone"]]
            for d in fact_days:
                prob = d.get("trap_probability")
                rows.append([
                    d.get("date", "?"),
                    d.get("trap_type") or "n/a",
                    "n/a" if prob is None else f"{prob:.0%}",
                    d.get("crowded_side") or "n/a",
                    d.get("liquidity_hunt_zone") or "n/a",
                ])
            el.append(self._grid_table(styles, rows, [70, 68, 44, 78, 212]))

        if review is not None:
            el.append(self._heading(styles, "Next week — scenarios and positioning"))
            el.append(self._para(styles["BodyText"], review.next_week_outlook or ui["not_available"]))
        outlook = (facts or {}).get("latest_outlook") or {}
        scenarios = outlook.get("scenarios") or []
        if scenarios:
            rows = [["Scenario", "Prob.", "Target %", "Catalyst", "Invalidation"]]
            for s in scenarios[:4]:
                prob = s.get("probability")
                target = s.get("price_target_pct")
                rows.append([
                    str(s.get("type", "?")).upper(),
                    "n/a" if prob is None else f"{prob:.0%}",
                    "n/a" if target is None else f"{target:+.1f}",
                    s.get("key_catalyst", ""),
                    s.get("invalidation_condition", ""),
                ])
            el.append(self._spacer(4))
            el.append(self._grid_table(styles, rows, [62, 40, 50, 165, 155]))

        if review is not None:
            el.append(self._heading(styles, "The week reviewed"))
            el.append(self._para(styles["BodyText"], review.week_reviewed or ui["not_available"]))
            if review.watch_items:
                el.append(self._heading(styles, "Watch items"))
                for item in review.watch_items:
                    el.append(self._para(styles["BodyText"], f"• {item}"))

        # ── 2. Accountability — the scoreboard the product answers to ────────
        el.append(self._heading(styles, "Accountability — scored against reference models"))
        el.append(self._para(
            styles["MetaText"],
            "The references are measuring sticks, not products: XGBoost is our own "
            "internal ML model, always-UP and persistence are naive rules. The "
            "simulation's claim to exist is beating them over a credible sample.",
        ))
        el.append(self._spacer(4))
        rows = [["Date", "Short bias", "Medium bias", "Conf.", "Next-day move", "Hit"]]
        for r in digest.days:
            move = (
                f"{r.next_day_pct:+.2f}% ({r.next_day_realized})"
                if r.next_day_pct is not None
                else "pending"
            )
            hit = "—" if r.short_hit is None else ("hit" if r.short_hit else "MISS")
            rows.append([
                r.simulation_date.isoformat(), r.short_bias, r.medium_bias,
                f"{r.confidence:.0%}", move, hit,
            ])
        el.append(self._grid_table(styles, rows, [78, 72, 78, 48, 136, 60]))
        el.append(self._spacer(4))
        self._scoring_block(el, styles, ui, "Short-term verdicts (judged at 1 day)",
                            digest.short_report, with_baselines=True)
        self._scoring_block(el, styles, ui, "Medium-term verdicts (judged at 7 days)",
                            digest.medium_report, with_baselines=False)
        el.append(self._para(
            styles["Warning"],
            f"One week is far below the {MIN_CREDIBLE_SAMPLE}-day credibility floor — "
            f"weekly numbers describe the week; only the cumulative record can claim skill.",
        ))

        if review is not None:
            el.append(self._heading(styles, "Risk & limitations"))
            el.append(self._para(styles["BodyText"], review.risk_note or ui["not_available"]))

        doc.build(el)
        return path

    # ── Weekly-specific pieces ────────────────────────────────────────────────

    def _bootstrap_weekly_document(self, digest: WeeklyDigest, ui: dict, path: Path):
        from reportlab.lib.pagesizes import A4
        from reportlab.platypus import BaseDocTemplate, Frame, PageTemplate

        left = right = 54
        doc = BaseDocTemplate(
            str(path), pagesize=A4,
            leftMargin=left, rightMargin=right, topMargin=72, bottomMargin=54,
        )
        frame = Frame(doc.leftMargin, doc.bottomMargin, doc.width, doc.height, id="main")
        header = (
            f"{digest.symbol} · Weekly Behavioral Review — "
            f"{digest.week_start.isoformat()} → {digest.week_end.isoformat()}"
        )
        disclaimer = ui["disclaimer"]

        def _header_footer(canvas, doc):
            body, bold = _get_unicode_fonts()
            canvas.saveState()
            canvas.setFillColorRGB(0.04, 0.14, 0.26)
            canvas.rect(0, A4[1] - 42, A4[0], 42, fill=1, stroke=0)
            canvas.setFont(bold, 9)
            canvas.setFillColorRGB(1, 1, 1)
            canvas.drawString(left, A4[1] - 27, header)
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

    def _week_chips(self, digest: WeeklyDigest, styles: dict, ui: dict):
        from reportlab.lib import colors
        from reportlab.platypus import Table, TableStyle

        chips: list[tuple[str, str, str]] = []
        if digest.week_pct is not None:
            chips.append((
                "Realized week move",
                f"{digest.week_pct:+.2f}% · {digest.week_realized}",
                _BIAS_COLORS.get(digest.week_realized or "", "#666666"),
            ))
        else:
            chips.append(("Realized week move", "pending", "#666666"))
        short = digest.short_report
        if short is not None and short.n_evaluated:
            chips.append((
                "Short-term this week",
                f"{short.hit_rate:.0%} on {short.n_evaluated}d",
                "#1B4F72",
            ))
        else:
            chips.append(("Short-term this week", "pending", "#666666"))
        medium = digest.medium_report
        pending = medium.n_skipped_no_realized_price if medium else 0
        if medium is not None and medium.n_evaluated:
            chips.append((
                "Medium-term (7d)",
                f"{medium.hit_rate:.0%} on {medium.n_evaluated}d",
                "#1B4F72",
            ))
        else:
            chips.append(("Medium-term (7d)", f"{pending} pending", "#666666"))
        chips.append((
            "Days with runs",
            f"{len(digest.days)} / 7",
            "#1B4F72" if not digest.n_missed_days else "#7D3C00",
        ))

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

    def _scoring_block(
        self,
        el: list,
        styles: dict,
        ui: dict,
        title: str,
        report: TrackRecordReport | None,
        with_baselines: bool,
    ) -> None:
        el.append(self._subheading(styles, title))
        if report is None or report.n_evaluated == 0:
            pending = report.n_skipped_no_realized_price if report else 0
            el.append(self._para(
                styles["BodyText"],
                f"Nothing scoreable yet — {pending} verdict(s) pending a realized close "
                f"(they resolve in next week's report).",
            ))
            el.append(self._spacer(4))
            return
        pairs = [
            ("Hit rate", f"{report.hit_rate:.0%} on {report.n_evaluated} day(s)"),
            ("Pending", f"{report.n_skipped_no_realized_price} verdict(s)"),
        ]
        if with_baselines:
            b = report.baselines
            pairs += [
                ("Reference — XGBoost (internal ML)",
                 "n/a" if b.xgboost is None else f"{b.xgboost:.0%} (n={b.xgboost_n})"),
                ("Reference — always-UP (naive rule)",
                 "n/a" if b.always_up is None else f"{b.always_up:.0%}"),
                ("Reference — persistence (naive rule)",
                 "n/a" if b.persistence is None else f"{b.persistence:.0%} (n={b.persistence_n})"),
            ]
        el.append(self._kv_table(styles, ui, pairs))
        el.append(self._spacer(4))
