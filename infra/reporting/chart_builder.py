"""Chart generation for daily financial report artifacts."""
from __future__ import annotations

import math
from pathlib import Path

from ai.prompts.crypto.report_writer_prompt import FEATURE_LABELS
from core.domain.reporting import ChartArtifact, DailyFinancialReport


class ChartBuilder:
    """Generate professional PNG charts from a structured report."""

    # ── Public API ────────────────────────────────────────────────────────────

    def build(self, report: DailyFinancialReport, output_dir: Path) -> list[ChartArtifact]:
        charts_dir = output_dir / "charts"
        charts_dir.mkdir(parents=True, exist_ok=True)

        plt = self._load_pyplot()
        artifacts = [
            self._build_price_volume_chart(report, charts_dir, plt),
            self._build_sentiment_chart(report, charts_dir, plt),
            self._build_feature_importance_chart(report, charts_dir, plt),
        ]

        rsi_chart = self._build_rsi_chart(report, charts_dir, plt)
        if rsi_chart:
            artifacts.append(rsi_chart)

        scenario_chart = self._build_scenario_chart(report, charts_dir, plt)
        if scenario_chart:
            artifacts.append(scenario_chart)

        plt.close("all")
        return artifacts

    # ── Technical indicator helpers ───────────────────────────────────────────

    def _compute_sma(self, values: list[float], window: int) -> list[float | None]:
        """Simple moving average; returns None for the first window-1 points."""
        result: list[float | None] = []
        for i in range(len(values)):
            if i < window - 1:
                result.append(None)
            else:
                result.append(sum(values[i - window + 1 : i + 1]) / window)
        return result

    def _compute_bollinger(
        self, closes: list[float], window: int = 20, std_mult: float = 2.0
    ) -> tuple[list[float | None], list[float | None], list[float | None]]:
        """Bollinger Bands: returns (upper, mid, lower) with None for warm-up period."""
        upper: list[float | None] = []
        mid: list[float | None] = []
        lower: list[float | None] = []
        for i in range(len(closes)):
            if i < window - 1:
                upper.append(None)
                mid.append(None)
                lower.append(None)
            else:
                window_data = closes[i - window + 1 : i + 1]
                mean = sum(window_data) / window
                variance = sum((x - mean) ** 2 for x in window_data) / window
                std = math.sqrt(variance)
                upper.append(mean + std_mult * std)
                mid.append(mean)
                lower.append(mean - std_mult * std)
        return upper, mid, lower

    def _compute_rsi(self, closes: list[float], period: int = 14) -> list[float | None]:
        """RSI via Wilder's smoothing method."""
        result: list[float | None] = [None] * len(closes)
        if len(closes) < period + 1:
            return result
        gains: list[float] = []
        losses: list[float] = []
        for i in range(1, len(closes)):
            delta = closes[i] - closes[i - 1]
            gains.append(max(delta, 0.0))
            losses.append(max(-delta, 0.0))
        avg_gain = sum(gains[:period]) / period
        avg_loss = sum(losses[:period]) / period
        for i in range(period, len(closes)):
            if avg_loss == 0.0:
                result[i] = 100.0
            else:
                rs = avg_gain / avg_loss
                result[i] = 100.0 - (100.0 / (1.0 + rs))
            idx = i - 1
            if idx < len(gains):
                avg_gain = (avg_gain * (period - 1) + gains[idx]) / period
                avg_loss = (avg_loss * (period - 1) + losses[idx]) / period
        return result

    # ── Style helper ──────────────────────────────────────────────────────────

    def _apply_style(self, fig, ax) -> None:
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)
        ax.grid(axis="y", linestyle="--", alpha=0.35, color="#CCCCCC")
        fig.patch.set_facecolor("#FAFAFA")
        ax.set_facecolor("#FAFAFA")

    # ── Chart 1: Price + Volume with MAs and Bollinger Bands ─────────────────

    def _build_price_volume_chart(
        self, report: DailyFinancialReport, charts_dir: Path, plt
    ) -> ChartArtifact:
        path = charts_dir / "price_volume.png"
        fig, ax_price = plt.subplots(figsize=(11, 5))
        ax_vol = ax_price.twinx()

        prices = report.snapshot.prices
        symbol = report.snapshot.symbol
        lookback = report.snapshot.lookback_days

        if prices:
            dates = [p.date.isoformat() for p in prices]
            closes = [p.close for p in prices]
            volumes = [p.volume / 1_000_000 for p in prices]

            # Color-coded volume bars: green = up day, red = down day
            vol_colors = []
            for p in prices:
                if hasattr(p, "open") and p.open is not None:
                    vol_colors.append("#27AE60" if p.close >= p.open else "#E74C3C")
                else:
                    vol_colors.append("#27AE60" if p.price_change_pct >= 0 else "#E74C3C")

            ax_vol.bar(dates, volumes, color=vol_colors, alpha=0.30, label="Volume (M)", zorder=1)

            # Bollinger Bands (20-day)
            bb_upper, bb_mid, bb_lower = self._compute_bollinger(closes, window=min(20, len(closes)))
            valid_idx = [i for i, v in enumerate(bb_upper) if v is not None]
            if valid_idx:
                vd = [dates[i] for i in valid_idx]
                ax_price.fill_between(
                    vd,
                    [bb_lower[i] for i in valid_idx],  # type: ignore[index]
                    [bb_upper[i] for i in valid_idx],  # type: ignore[index]
                    alpha=0.10,
                    color="#1B4F72",
                    label="BB(20)",
                    zorder=2,
                )
                ax_price.plot(
                    vd,
                    [bb_mid[i] for i in valid_idx],
                    color="#1B4F72",
                    linewidth=0.8,
                    linestyle="--",
                    alpha=0.6,
                    zorder=3,
                )

            # SMA lines
            sma7 = self._compute_sma(closes, window=7)
            sma20 = self._compute_sma(closes, window=min(20, len(closes)))
            sma7_valid = [(dates[i], sma7[i]) for i in range(len(sma7)) if sma7[i] is not None]
            sma20_valid = [(dates[i], sma20[i]) for i in range(len(sma20)) if sma20[i] is not None]
            if sma7_valid:
                ax_price.plot(
                    [x[0] for x in sma7_valid],
                    [x[1] for x in sma7_valid],
                    color="#E67E22",
                    linewidth=1.3,
                    linestyle="--",
                    label="SMA(7)",
                    zorder=4,
                )
            if sma20_valid:
                ax_price.plot(
                    [x[0] for x in sma20_valid],
                    [x[1] for x in sma20_valid],
                    color="#8E44AD",
                    linewidth=1.3,
                    linestyle="--",
                    label="SMA(20)",
                    zorder=4,
                )

            # Price line
            ax_price.plot(dates, closes, color="#154c79", linewidth=2.2, label="Close", zorder=5)

            # Annotate last close
            last_close = closes[-1]
            ax_price.annotate(
                f"${last_close:,.0f}",
                xy=(dates[-1], last_close),
                xytext=(-45, 12),
                textcoords="offset points",
                fontsize=8.5,
                color="#154c79",
                fontweight="bold",
                arrowprops={"arrowstyle": "->", "color": "#154c79", "lw": 1.0},
            )

            ax_price.tick_params(axis="x", rotation=45, labelsize=7)
            from matplotlib.ticker import FuncFormatter
            ax_price.yaxis.set_major_formatter(FuncFormatter(lambda x, _: f"${x:,.0f}"))
            ax_price.set_ylabel("Price (USD)", fontsize=9)
            ax_vol.set_ylabel("Volume (M BTC)", fontsize=9, color="#666666")
            ax_vol.tick_params(axis="y", labelcolor="#666666", labelsize=7)

            lines1, labels1 = ax_price.get_legend_handles_labels()
            lines2, labels2 = ax_vol.get_legend_handles_labels()
            ax_price.legend(lines1 + lines2, labels1 + labels2, loc="upper left", fontsize=7.5, framealpha=0.7)
        else:
            ax_price.text(0.5, 0.5, "No price data available", ha="center", va="center", transform=ax_price.transAxes)

        ax_price.set_title(f"{symbol} — {lookback}-Day Price Structure with Technical Overlays", fontsize=11, fontweight="bold", pad=10)
        self._apply_style(fig, ax_price)
        fig.tight_layout()
        fig.savefig(path, dpi=160, bbox_inches="tight")
        return ChartArtifact(
            key="price_volume",
            title="Price Structure & Volume",
            description=f"{lookback}-day closing price with SMA(7), SMA(20), Bollinger Bands(20), and color-coded volume (green=up day, red=down day).",
            path=path,
        )

    # ── Chart 2: Sentiment Dashboard (all 5 scores) ───────────────────────────

    def _build_sentiment_chart(
        self, report: DailyFinancialReport, charts_dir: Path, plt
    ) -> ChartArtifact:
        path = charts_dir / "sentiment_trend.png"
        fig, ax = plt.subplots(figsize=(11, 4.5))

        sentiments = report.snapshot.sentiments[-7:]
        if sentiments:
            dates = [s.date.isoformat() for s in sentiments]
            series = {
                "Overall": ([s.overall_sentiment for s in sentiments], "#154c79", 2.5, "o"),
                "Bitcoin": ([s.bitcoin_sentiment for s in sentiments], "#E67E22", 1.6, "s"),
                "Trader": ([s.trader_sentiment for s in sentiments], "#27AE60", 1.6, "^"),
                "Fed": ([s.fed_sentiment for s in sentiments], "#8E44AD", 1.4, "D"),
                "Politics": ([s.politics_sentiment for s in sentiments], "#E74C3C", 1.4, "v"),
            }
            for label, (vals, color, lw, marker) in series.items():
                ax.plot(dates, vals, marker=marker, linewidth=lw, color=color, label=label, markersize=5)

            # Reference zones
            ax.axhline(0, color="#333333", linewidth=0.9, linestyle="--", alpha=0.5)
            ax.fill_between(dates, 0.2, 1.05, alpha=0.06, color="#27AE60", label="_nolegend_")
            ax.fill_between(dates, -1.05, -0.2, alpha=0.06, color="#E74C3C", label="_nolegend_")
            ax.axhline(0.2, color="#27AE60", linewidth=0.6, linestyle=":", alpha=0.5)
            ax.axhline(-0.2, color="#E74C3C", linewidth=0.6, linestyle=":", alpha=0.5)

            ax.tick_params(axis="x", rotation=45, labelsize=7)
            ax.set_ylim(-1.1, 1.1)
            ax.set_ylabel("Sentiment Score", fontsize=9)
            ax.legend(loc="upper left", fontsize=7.5, framealpha=0.75, ncol=2)

            # Axis labels for zones
            ax.text(dates[0], 0.22, "Constructive", fontsize=7, color="#27AE60", alpha=0.7)
            ax.text(dates[0], -0.32, "Cautious", fontsize=7, color="#E74C3C", alpha=0.7)
        else:
            ax.text(0.5, 0.5, "No sentiment data available", ha="center", va="center", transform=ax.transAxes)

        ax.set_title("7-Day Sentiment Dashboard — All Buckets", fontsize=11, fontweight="bold", pad=10)
        self._apply_style(fig, ax)
        fig.tight_layout()
        fig.savefig(path, dpi=160, bbox_inches="tight")
        return ChartArtifact(
            key="sentiment_trend",
            title="Sentiment Dashboard",
            description="7-day trajectory for all 5 sentiment buckets: Overall, Bitcoin-specific, Trader/Institutional, Fed, and Politics. Shaded zones indicate constructive (>+0.2) and cautious (<-0.2) regimes.",
            path=path,
        )

    # ── Chart 3: Feature Importance with labels and color gradient ────────────

    def _build_feature_importance_chart(
        self, report: DailyFinancialReport, charts_dir: Path, plt
    ) -> ChartArtifact:
        path = charts_dir / "feature_importance.png"
        fig, ax = plt.subplots(figsize=(10, 5))

        prediction = report.snapshot.prediction
        if prediction and prediction.feature_importance:
            top_items = sorted(
                prediction.feature_importance.items(),
                key=lambda item: item[1],
                reverse=True,
            )[:10]
            raw_labels = [name for name, _ in reversed(top_items)]
            human_labels = [FEATURE_LABELS.get(name, name.replace("_", " ")).title() for name in raw_labels]
            values = [v for _, v in reversed(top_items)]

            # Color gradient based on importance value
            import matplotlib.cm as cm
            norm_vals = [v / max(values) if max(values) > 0 else 0 for v in values]
            colors = [cm.RdYlGn_r(0.1 + 0.7 * (1.0 - n)) for n in norm_vals]

            bars = ax.barh(human_labels, values, color=colors, edgecolor="white", linewidth=0.5)

            # Importance value labels on bars
            for bar, val in zip(bars, values):
                ax.text(
                    bar.get_width() + 0.003,
                    bar.get_y() + bar.get_height() / 2,
                    f"{val:.3f}",
                    va="center",
                    fontsize=8,
                    color="#333333",
                )
            ax.set_xlabel("Feature Importance Score", fontsize=9)
            ax.tick_params(axis="y", labelsize=8.5)
            ax.set_xlim(0, max(values) * 1.18 if values else 1.0)
        else:
            ax.text(0.5, 0.5, "No feature importance available", ha="center", va="center", transform=ax.transAxes)

        ax.set_title("XGBoost Feature Importance — Prediction Drivers", fontsize=11, fontweight="bold", pad=10)
        self._apply_style(fig, ax)
        ax.grid(axis="x", linestyle="--", alpha=0.35, color="#CCCCCC")
        ax.grid(axis="y", linestyle="", alpha=0)
        fig.tight_layout()
        fig.savefig(path, dpi=160, bbox_inches="tight")
        return ChartArtifact(
            key="feature_importance",
            title="Feature Importance",
            description="Top model drivers behind the latest daily prediction, color-coded by relative importance (dark red = highest). Human-readable feature labels shown.",
            path=path,
        )

    # ── Chart 4: RSI Indicator ─────────────────────────────────────────────────

    def _build_rsi_chart(
        self, report: DailyFinancialReport, charts_dir: Path, plt
    ) -> ChartArtifact | None:
        prices = report.snapshot.prices
        if len(prices) < 16:
            return None

        path = charts_dir / "rsi_indicator.png"
        closes = [p.close for p in prices]
        dates = [p.date.isoformat() for p in prices]
        rsi_values = self._compute_rsi(closes, period=14)

        fig, ax = plt.subplots(figsize=(11, 3.0))

        # Shaded overbought / oversold zones
        ax.fill_between(dates, 70, 100, alpha=0.08, color="#E74C3C")
        ax.fill_between(dates, 0, 30, alpha=0.08, color="#27AE60")

        # Reference lines
        for level, color, label in [(70, "#E74C3C", "Overbought (70)"), (50, "#888888", "Midline (50)"), (30, "#27AE60", "Oversold (30)")]:
            ax.axhline(level, color=color, linewidth=0.8, linestyle="--", alpha=0.7, label=label)

        # RSI line with color segments
        valid_pairs = [(dates[i], rsi_values[i]) for i in range(len(rsi_values)) if rsi_values[i] is not None]
        if valid_pairs:
            vdates = [p[0] for p in valid_pairs]
            vrsi = [p[1] for p in valid_pairs]
            # Draw single line first (background)
            ax.plot(vdates, vrsi, color="#555555", linewidth=1.2, alpha=0.3)
            # Color segments
            for i in range(len(vrsi) - 1):
                seg_color = "#E74C3C" if vrsi[i] > 70 else ("#27AE60" if vrsi[i] < 30 else "#2980B9")
                ax.plot(vdates[i : i + 2], vrsi[i : i + 2], color=seg_color, linewidth=2.0)

        ax.set_ylim(0, 100)
        ax.set_ylabel("RSI (14)", fontsize=9)
        ax.tick_params(axis="x", rotation=45, labelsize=7)
        ax.legend(loc="upper left", fontsize=7, framealpha=0.7, ncol=3)

        current_rsi = next((v for v in reversed(rsi_values) if v is not None), None)
        title_suffix = f" — Current: {current_rsi:.1f}" if current_rsi is not None else ""
        ax.set_title(f"{report.snapshot.symbol} RSI(14){title_suffix}", fontsize=11, fontweight="bold", pad=10)
        self._apply_style(fig, ax)
        ax.grid(axis="y", linestyle="--", alpha=0.25, color="#CCCCCC")
        fig.tight_layout()
        fig.savefig(path, dpi=160, bbox_inches="tight")
        return ChartArtifact(
            key="rsi_indicator",
            title="RSI Momentum Indicator",
            description="14-day Relative Strength Index. Red segments = overbought (>70), green = oversold (<30), blue = neutral. Dashed reference lines at 30, 50, and 70.",
            path=path,
        )

    # ── Chart 5: Scenario Probability Distribution ────────────────────────────

    def _build_scenario_chart(
        self, report: DailyFinancialReport, charts_dir: Path, plt
    ) -> ChartArtifact | None:
        if not report.scenarios:
            return None

        path = charts_dir / "scenario_outlook.png"
        fig, ax = plt.subplots(figsize=(8, 3.2))

        color_map = {"Bull": "#27AE60", "Base": "#7F8C8D", "Bear": "#E74C3C"}
        names, probs, colors, targets = [], [], [], []

        for scenario in report.scenarios:
            raw_prob = scenario.probability or "0%"
            try:
                prob_val = float(raw_prob.replace("%", "").strip())
            except ValueError:
                prob_val = 0.0
            names.append(scenario.name)
            probs.append(prob_val)
            colors.append(color_map.get(scenario.name, "#888888"))
            tgt = f"${scenario.price_target:,.0f}" if scenario.price_target is not None else "N/A"
            targets.append(tgt)

        # Horizontal bars
        y_pos = list(range(len(names)))
        bars = ax.barh(y_pos, probs, color=colors, edgecolor="white", linewidth=0.8, height=0.55)

        # Annotate bars with probability and price target
        for i, (bar, prob, tgt) in enumerate(zip(bars, probs, targets)):
            ax.text(
                bar.get_width() + 0.8,
                bar.get_y() + bar.get_height() / 2,
                f"{prob:.0f}%  |  Target: {tgt}",
                va="center",
                fontsize=8.5,
                color="#333333",
                fontweight="bold",
            )

        ax.set_yticks(y_pos)
        ax.set_yticklabels(names, fontsize=10, fontweight="bold")
        ax.set_xlabel("Probability (%)", fontsize=9)
        ax.set_xlim(0, 110)
        ax.set_title("Scenario Probability Distribution", fontsize=11, fontweight="bold", pad=10)
        self._apply_style(fig, ax)
        ax.grid(axis="x", linestyle="--", alpha=0.35, color="#CCCCCC")
        ax.grid(axis="y", linestyle="", alpha=0)
        fig.tight_layout()
        fig.savefig(path, dpi=160, bbox_inches="tight")
        return ChartArtifact(
            key="scenario_outlook",
            title="Scenario Probability Outlook",
            description="Probability distribution across Bull, Base, and Bear scenarios with associated price targets.",
            path=path,
        )

    # ── Utility ───────────────────────────────────────────────────────────────

    def _load_pyplot(self):
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        return plt
