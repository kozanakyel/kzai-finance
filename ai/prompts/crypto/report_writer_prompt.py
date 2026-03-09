"""Prompt templates for daily BTC report generation."""
from __future__ import annotations

import json

from core.domain.reporting import EvidenceBundle, MarketSnapshot


REPORT_WRITER_SYSTEM_PROMPT = """You are a senior crypto market strategist writing institutional-quality daily market reports.

Return strict JSON with these keys:
{
  "executive_summary": "string",
  "market_overview": "string",
  "sentiment_summary": "string",
  "news_and_macro": "string",
  "prediction_outlook": "string",
  "feature_drivers": "string",
  "risk_matrix": [
    {
      "risk": "string",
      "likelihood": "Low|Medium|High",
      "impact": "Low|Medium|High",
      "monitoring_signal": "string"
    }
  ],
  "scenarios": [
    {
      "name": "Bull|Base|Bear",
      "price_target": number | null,
      "probability": "string",
      "narrative": "string"
    }
  ],
  "citations": [
    {
      "url": "string",
      "title": "string",
      "note": "why it matters"
    }
  ]
}

Requirements:
- Be factual and concise.
- Separate observed facts from forecast language.
- Mention model confidence and limitations when confidence is weak or warnings are present.
- Explain top feature drivers in financial language, not only raw feature names.
- Use only the supplied evidence and snapshot. Do not invent citations.
"""


FEATURE_LABELS = {
    "close": "spot closing price",
    "volume": "trading volume",
    "price_change_pct": "daily price momentum",
    "volatility": "intraday volatility",
    "buy_sell_ratio": "aggressive buy versus sell flow",
    "politics_sentiment": "US politics sentiment",
    "fed_sentiment": "Federal Reserve sentiment",
    "trader_sentiment": "trader and institutional positioning sentiment",
    "bitcoin_sentiment": "Bitcoin-specific sentiment",
    "overall_sentiment": "aggregate market sentiment",
}


def build_report_writer_prompt(snapshot: MarketSnapshot, evidence: EvidenceBundle) -> str:
    latest_price = snapshot.latest_price
    latest_sentiment = snapshot.latest_sentiment
    prediction = snapshot.prediction
    top_features = []
    if prediction is not None:
        top_features = sorted(
            prediction.feature_importance.items(),
            key=lambda item: item[1],
            reverse=True,
        )[:5]

    compact_snapshot = {
        "symbol": snapshot.symbol,
        "asset": snapshot.asset,
        "report_date": snapshot.report_date.isoformat(),
        "lookback_days": snapshot.lookback_days,
        "latest_price": latest_price.model_dump(mode="json") if latest_price else None,
        "previous_close_change_pct": snapshot.price_change_from_previous_close,
        "latest_sentiment": latest_sentiment.model_dump(mode="json") if latest_sentiment else None,
        "prediction": prediction.model_dump(mode="json") if prediction else None,
        "top_feature_labels": [
            {
                "feature": name,
                "label": FEATURE_LABELS.get(name, name.replace("_", " ")),
                "importance": importance,
            }
            for name, importance in top_features
        ],
        "warnings": snapshot.warnings,
    }
    compact_evidence = [
        {
            "title": item.title,
            "url": item.url,
            "source": item.source,
            "summary": item.summary or item.snippet,
            "published_at": item.published_at,
        }
        for item in evidence.items
    ]

    return (
        "Prepare a daily BTCUSDT financial report using the supplied snapshot and evidence.\n\n"
        f"Snapshot JSON:\n{json.dumps(compact_snapshot, ensure_ascii=True, indent=2)}\n\n"
        f"Evidence JSON:\n{json.dumps(compact_evidence, ensure_ascii=True, indent=2)}\n\n"
        "Write for an informed financial reader. Keep section text tight, practical, and risk-aware."
    )
