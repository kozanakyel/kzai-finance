"""Chart generation for daily financial report artifacts."""
from __future__ import annotations

from pathlib import Path

from core.domain.reporting import ChartArtifact, DailyFinancialReport


class ChartBuilder:
    """Generate PNG charts from a structured report."""

    def build(self, report: DailyFinancialReport, output_dir: Path) -> list[ChartArtifact]:
        charts_dir = output_dir / "charts"
        charts_dir.mkdir(parents=True, exist_ok=True)

        plt = self._load_pyplot()
        artifacts = [
            self._build_price_volume_chart(report, charts_dir, plt),
            self._build_sentiment_chart(report, charts_dir, plt),
            self._build_feature_importance_chart(report, charts_dir, plt),
        ]
        plt.close("all")
        return artifacts

    def _load_pyplot(self):
        import matplotlib

        matplotlib.use("Agg")
        import matplotlib.pyplot as plt

        return plt

    def _build_price_volume_chart(self, report: DailyFinancialReport, charts_dir: Path, plt) -> ChartArtifact:
        path = charts_dir / "price_volume.png"
        fig, axis_price = plt.subplots(figsize=(10, 4.5))
        axis_volume = axis_price.twinx()

        prices = report.snapshot.prices
        if prices:
            dates = [item.date.isoformat() for item in prices]
            closes = [item.close for item in prices]
            volumes = [item.volume / 1_000_000 for item in prices]
            axis_price.plot(dates, closes, color="#154c79", linewidth=2.2, label="Close")
            axis_volume.bar(dates, volumes, color="#8ab6d6", alpha=0.25, label="Volume (M)")
            axis_price.tick_params(axis="x", rotation=45)
            axis_price.set_ylabel("Close")
            axis_volume.set_ylabel("Volume (M)")
        else:
            axis_price.text(0.5, 0.5, "No price data available", ha="center", va="center", transform=axis_price.transAxes)
        axis_price.set_title("BTCUSDT 30-Day Close and Volume")
        fig.tight_layout()
        fig.savefig(path, dpi=160, bbox_inches="tight")
        return ChartArtifact(
            key="price_volume",
            title="Price and Volume",
            description="30-day closing price with daily traded volume.",
            path=path,
        )

    def _build_sentiment_chart(self, report: DailyFinancialReport, charts_dir: Path, plt) -> ChartArtifact:
        path = charts_dir / "sentiment_trend.png"
        fig, axis = plt.subplots(figsize=(10, 4.5))

        sentiments = report.snapshot.sentiments[-7:]
        if sentiments:
            dates = [item.date.isoformat() for item in sentiments]
            axis.plot(dates, [item.overall_sentiment for item in sentiments], marker="o", linewidth=2.0, label="Overall")
            axis.plot(dates, [item.bitcoin_sentiment for item in sentiments], marker="o", linewidth=1.5, label="Bitcoin")
            axis.plot(dates, [item.fed_sentiment for item in sentiments], marker="o", linewidth=1.5, label="Fed")
            axis.tick_params(axis="x", rotation=45)
            axis.set_ylim(-1.05, 1.05)
            axis.legend()
        else:
            axis.text(0.5, 0.5, "No sentiment data available", ha="center", va="center", transform=axis.transAxes)
        axis.set_title("7-Day Sentiment Trend")
        axis.set_ylabel("Sentiment Score")
        fig.tight_layout()
        fig.savefig(path, dpi=160, bbox_inches="tight")
        return ChartArtifact(
            key="sentiment_trend",
            title="Sentiment Trend",
            description="7-day trajectory for overall, Bitcoin, and Fed sentiment.",
            path=path,
        )

    def _build_feature_importance_chart(self, report: DailyFinancialReport, charts_dir: Path, plt) -> ChartArtifact:
        path = charts_dir / "feature_importance.png"
        fig, axis = plt.subplots(figsize=(10, 5))

        prediction = report.snapshot.prediction
        if prediction and prediction.feature_importance:
            top_items = sorted(
                prediction.feature_importance.items(),
                key=lambda item: item[1],
                reverse=True,
            )[:10]
            labels = [name for name, _ in reversed(top_items)]
            values = [value for _, value in reversed(top_items)]
            axis.barh(labels, values, color="#c97b63")
        else:
            axis.text(0.5, 0.5, "No feature importance available", ha="center", va="center", transform=axis.transAxes)
        axis.set_title("Top Feature Importances")
        axis.set_xlabel("Importance")
        fig.tight_layout()
        fig.savefig(path, dpi=160, bbox_inches="tight")
        return ChartArtifact(
            key="feature_importance",
            title="Feature Importance",
            description="Top ten model drivers behind the latest daily prediction.",
            path=path,
        )
