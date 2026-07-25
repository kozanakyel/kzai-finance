"""Institutional-style charts for the customer behavioral report (plan 011).

Deterministic matplotlib over ``CustomerReportBundle`` data — no LLM, no
network. Consistent Glassnode/Bloomberg-leaning theme: white ground, navy
titles, slate axes, restrained accent colors, a source footer on every chart.
Chart labels stay in English by design (financial-chart convention); the PDF
chrome around them is localized.
"""
from __future__ import annotations

from pathlib import Path

from core.domain.customer_report import CustomerReportBundle
from core.domain.reporting import ChartArtifact

NAVY = "#0A2540"
SLATE = "#5B6B7A"
GRID = "#E6EAF0"
GREEN = "#1E8449"
RED = "#C0392B"
AMBER = "#D35400"
BLUE = "#2F6FB2"
GRAY = "#9AA5B1"

_BIAS_COLORS = {"bullish": GREEN, "bearish": RED, "neutral": GRAY}


class CustomerChartBuilder:
    """Render the report's PNG charts into ``<output_dir>/charts``."""

    def build(self, bundle: CustomerReportBundle, output_dir: Path) -> list[ChartArtifact]:
        charts_dir = output_dir / "charts"
        charts_dir.mkdir(parents=True, exist_ok=True)
        plt = self._load_pyplot()

        builders = (
            self._price_volume,
            self._pressure_herding,
            self._verdict_strip,
            self._scenarios,
            self._sentiment_dims,
            self._ga_fitness,
        )
        artifacts: list[ChartArtifact] = []
        for build_one in builders:
            artifact = build_one(bundle, charts_dir, plt)
            if artifact is not None:
                artifacts.append(artifact)
        plt.close("all")
        return artifacts

    # ── Theme helpers ─────────────────────────────────────────────────────────

    @staticmethod
    def _load_pyplot():
        import matplotlib

        matplotlib.use("Agg")
        import matplotlib.pyplot as plt

        return plt

    def _style_axis(self, ax) -> None:
        ax.set_facecolor("white")
        for spine in ("top", "right"):
            ax.spines[spine].set_visible(False)
        for spine in ("left", "bottom"):
            ax.spines[spine].set_color(SLATE)
            ax.spines[spine].set_linewidth(0.8)
        ax.tick_params(colors=SLATE, labelsize=8)
        ax.grid(True, color=GRID, linewidth=0.7, alpha=0.9)
        ax.set_axisbelow(True)

    def _finish(self, fig, ax_or_axes, bundle: CustomerReportBundle, title: str, path: Path) -> None:
        axes = ax_or_axes if isinstance(ax_or_axes, (list, tuple)) else [ax_or_axes]
        axes[0].set_title(title, color=NAVY, fontsize=11, fontweight="bold", loc="left", pad=12)
        fig.text(
            0.99,
            0.01,
            f"KZAI Finance · {bundle.symbol} · data as of {bundle.report_date.isoformat()}",
            ha="right",
            va="bottom",
            fontsize=6.5,
            color=GRAY,
        )
        fig.patch.set_facecolor("white")
        fig.tight_layout(rect=(0, 0.03, 1, 1))
        fig.savefig(path, dpi=150, facecolor="white")

    # ── Charts ────────────────────────────────────────────────────────────────

    def _price_volume(self, bundle, charts_dir: Path, plt) -> ChartArtifact | None:
        if len(bundle.prices) < 5:
            return None
        dates = [p.date for p in bundle.prices]
        closes = [p.close for p in bundle.prices]
        volumes = [p.volume for p in bundle.prices]

        fig, ax = plt.subplots(figsize=(7.2, 3.6))
        self._style_axis(ax)
        ax.plot(dates, closes, color=NAVY, linewidth=1.6, label="Close")

        window = 20
        if len(closes) >= window:
            sma, upper, lower = [], [], []
            for i in range(len(closes)):
                if i < window - 1:
                    sma.append(None), upper.append(None), lower.append(None)
                else:
                    seg = closes[i - window + 1 : i + 1]
                    mean = sum(seg) / window
                    std = (sum((x - mean) ** 2 for x in seg) / window) ** 0.5
                    sma.append(mean), upper.append(mean + 2 * std), lower.append(mean - 2 * std)
            ax.plot(dates, sma, color=BLUE, linewidth=1.0, alpha=0.9, label="SMA20")
            band_x = [d for d, u in zip(dates, upper) if u is not None]
            ax.fill_between(
                band_x,
                [u for u in upper if u is not None],
                [v for v in lower if v is not None],
                color=BLUE,
                alpha=0.08,
                linewidth=0,
            )
        ax.set_ylabel("Price", color=SLATE, fontsize=8)
        ax.legend(loc="upper left", fontsize=7, frameon=False)

        ax2 = ax.twinx()
        ax2.bar(dates, volumes, color=GRAY, alpha=0.35, width=0.8)
        ax2.set_ylim(0, max(volumes) * 4 if max(volumes) > 0 else 1)
        ax2.set_yticks([])
        for spine in ax2.spines.values():
            spine.set_visible(False)

        path = charts_dir / "price_volume.png"
        self._finish(fig, ax, bundle, f"{bundle.symbol} — price, SMA20 / Bollinger, volume", path)
        return ChartArtifact(key="price_volume", title="Price & volume", description="Close, SMA20, Bollinger band and volume", path=path)

    def _pressure_herding(self, bundle, charts_dir: Path, plt) -> ChartArtifact | None:
        runs = bundle.recent_llm_runs
        if len(runs) < 2:
            return None
        dates = [r.simulation_date for r in runs]
        buy = [r.total_buy_pressure for r in runs]
        sell = [r.total_sell_pressure for r in runs]
        herd = [r.herding_intensity for r in runs]

        fig, ax = plt.subplots(figsize=(7.2, 3.0))
        self._style_axis(ax)
        ax.plot(dates, buy, color=GREEN, linewidth=1.4, label="Buy pressure")
        ax.plot(dates, sell, color=RED, linewidth=1.4, label="Sell pressure")
        ax.fill_between(dates, buy, sell, where=[b >= s for b, s in zip(buy, sell)], color=GREEN, alpha=0.08, linewidth=0)
        ax.fill_between(dates, buy, sell, where=[b < s for b, s in zip(buy, sell)], color=RED, alpha=0.08, linewidth=0)
        ax.set_ylim(0, 1)
        ax.set_ylabel("Pressure share", color=SLATE, fontsize=8)

        if any(h is not None for h in herd):
            ax2 = ax.twinx()
            herd_x = [d for d, h in zip(dates, herd) if h is not None]
            herd_y = [h for h in herd if h is not None]
            ax2.plot(herd_x, herd_y, color=AMBER, linewidth=1.2, linestyle="--", label="Herding intensity")
            ax2.set_ylim(0, 1)
            ax2.tick_params(colors=AMBER, labelsize=7)
            for spine in ax2.spines.values():
                spine.set_visible(False)
            lines1, labels1 = ax.get_legend_handles_labels()
            lines2, labels2 = ax2.get_legend_handles_labels()
            ax.legend(lines1 + lines2, labels1 + labels2, loc="upper left", fontsize=7, frameon=False)
        else:
            ax.legend(loc="upper left", fontsize=7, frameon=False)

        path = charts_dir / "pressure_herding.png"
        self._finish(fig, ax, bundle, "Simulated population pressure & herding — stored daily runs", path)
        return ChartArtifact(key="pressure_herding", title="Pressure & herding", description="Buy/sell pressure and herding intensity across stored runs", path=path)

    def _verdict_strip(self, bundle, charts_dir: Path, plt) -> ChartArtifact | None:
        llm = {r.simulation_date: r for r in bundle.recent_llm_runs[-14:]}
        eng = {r.simulation_date: r for r in bundle.recent_engine_runs[-14:]}
        days = sorted(set(llm) | set(eng))
        if not days:
            return None

        fig, ax = plt.subplots(figsize=(7.2, 1.9))
        ax.set_facecolor("white")
        for i, day in enumerate(days):
            for row, source in ((1, llm), (0, eng)):
                run = source.get(day)
                color = _BIAS_COLORS.get(run.final_short_term_bias, GRAY) if run else "#F0F2F5"
                ax.add_patch(plt.Rectangle((i, row), 0.92, 0.92, color=color, alpha=0.95 if run else 1.0))
            a, b = llm.get(day), eng.get(day)
            if a and b and a.final_short_term_bias == b.final_short_term_bias:
                ax.plot(i + 0.46, 2.25, marker="o", markersize=3.5, color=NAVY)
        ax.set_xlim(-0.2, len(days))
        ax.set_ylim(-0.1, 2.6)
        ax.set_yticks([0.46, 1.46])
        ax.set_yticklabels(["Numeric engine", "LLM simulation"], fontsize=8, color=SLATE)
        ax.set_xticks([i + 0.46 for i in range(len(days))])
        ax.set_xticklabels([d.strftime("%m-%d") for d in days], fontsize=6.5, color=SLATE, rotation=45)
        for spine in ax.spines.values():
            spine.set_visible(False)
        ax.tick_params(length=0)
        ax.text(0, 2.55, "· dot = both tracks agree   green bullish / red bearish / gray neutral / light empty",
                fontsize=6.5, color=GRAY, va="top")

        path = charts_dir / "verdict_strip.png"
        self._finish(fig, ax, bundle, "Daily verdicts — LLM simulation vs numeric engine", path)
        return ChartArtifact(key="verdict_strip", title="Verdict history", description="Last 14 days of stored verdicts for both tracks", path=path)

    def _scenarios(self, bundle, charts_dir: Path, plt) -> ChartArtifact | None:
        run = bundle.simulation_run
        if run is None:
            return None
        scenario_set = (run.payload or {}).get("scenarios") or {}
        scenarios = scenario_set.get("scenarios") or []
        if not scenarios:
            return None

        names = [str(s.get("scenario_type", "?")).upper() for s in scenarios]
        probs = [float(s.get("probability") or 0.0) for s in scenarios]
        targets = [s.get("price_target_pct") for s in scenarios]
        palette = {"BULL": GREEN, "BASE": SLATE, "BEAR": RED}
        colors = [palette.get(n, BLUE) for n in names]

        fig, ax = plt.subplots(figsize=(6.4, 2.6))
        self._style_axis(ax)
        bars = ax.barh(names, probs, color=colors, alpha=0.9, height=0.55)
        ax.set_xlim(0, 1)
        ax.set_xlabel("Probability", color=SLATE, fontsize=8)
        for bar, prob, target in zip(bars, probs, targets):
            label = f"{prob:.0%}" + (f"  ·  target {target:+.1f}%" if target is not None else "")
            ax.text(bar.get_width() + 0.02, bar.get_y() + bar.get_height() / 2, label,
                    va="center", fontsize=7.5, color=NAVY)

        path = charts_dir / "scenarios.png"
        self._finish(fig, ax, bundle, "Simulated scenarios — probability & price target", path)
        return ChartArtifact(key="scenarios", title="Scenarios", description="Scenario probabilities with price targets", path=path)

    def _sentiment_dims(self, bundle, charts_dir: Path, plt) -> ChartArtifact | None:
        sent = bundle.latest_sentiment
        if sent is None:
            return None
        labels = ["Politics", "Fed", "Trader", "Bitcoin", "Overall"]
        values = [
            sent.politics_sentiment,
            sent.fed_sentiment,
            sent.trader_sentiment,
            sent.bitcoin_sentiment,
            sent.overall_sentiment,
        ]
        colors = [GREEN if v >= 0 else RED for v in values]

        fig, ax = plt.subplots(figsize=(6.4, 2.6))
        self._style_axis(ax)
        ax.bar(labels, values, color=colors, alpha=0.9, width=0.55)
        ax.axhline(0, color=SLATE, linewidth=0.8)
        ax.set_ylim(-1, 1)
        ax.set_ylabel("Score (−1 … +1)", color=SLATE, fontsize=8)

        path = charts_dir / "sentiment_dims.png"
        self._finish(fig, ax, bundle, f"News sentiment dimensions — {sent.date.isoformat()}", path)
        return ChartArtifact(key="sentiment_dims", title="Sentiment", description="Latest stored sentiment scores by dimension", path=path)

    def _ga_fitness(self, bundle, charts_dir: Path, plt) -> ChartArtifact | None:
        cal = bundle.calibration
        if cal is None:
            return None
        groups = ["In-sample", "Out-of-sample"]
        calibrated = [cal.best_fitness, cal.calibrated_oos_fitness]
        default = [cal.default_fitness, cal.default_oos_fitness]

        fig, ax = plt.subplots(figsize=(6.0, 2.8))
        self._style_axis(ax)
        x = range(len(groups))
        width = 0.32
        ax.bar([i - width / 2 for i in x], calibrated, width, color=NAVY, alpha=0.92, label="Calibrated θ")
        ax.bar([i + width / 2 for i in x], default, width, color=GRAY, alpha=0.85, label="Default θ")
        ax.set_xticks(list(x))
        ax.set_xticklabels(groups, fontsize=8, color=SLATE)
        ax.set_ylabel("Stylized-facts distance (lower = better)", color=SLATE, fontsize=7.5)
        ax.legend(loc="upper left", fontsize=7, frameon=False)
        badge_color = GREEN if cal.verdict == "MET" else AMBER
        ax.text(0.99, 0.95, cal.verdict, transform=ax.transAxes, ha="right", va="top",
                fontsize=10, fontweight="bold", color="white",
                bbox=dict(boxstyle="round,pad=0.35", facecolor=badge_color, edgecolor="none"))

        path = charts_dir / "ga_fitness.png"
        self._finish(fig, ax, bundle, f"GA calibration — {cal.calibration_date.isoformat()}", path)
        return ChartArtifact(key="ga_fitness", title="GA calibration", description="Calibrated vs default fitness, in-sample and holdout", path=path)
