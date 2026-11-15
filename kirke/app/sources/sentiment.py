"""Mood outside the simulation: the Crypto Fear and Greed index and its history."""
from __future__ import annotations

from datetime import datetime, timezone

from app.evidence.log import Datum
from app.infra import http
from app.sources.cache import DAILY, source
from app.sources.series import points, summarize
from app.shared.errors import ExternalAPIError

FNG = "https://api.alternative.me/fng/"


@source(ttl=DAILY)
async def fear_greed(days: int = 730) -> Datum:
    """The Crypto Fear and Greed index (0 extreme fear, 100 extreme greed), one value a day, oldest
    first, with its summary and the labels of the last two weeks."""
    answer = await http.get_json(FNG, params={"limit": int(days)})
    rows = sorted((datetime.fromtimestamp(int(d["timestamp"]), tz=timezone.utc).date().isoformat(), int(d["value"]),
                   d.get("value_classification")) for d in answer.get("data") or [])
    if not rows:
        raise ExternalAPIError("Alternative.me returned no Fear and Greed values")
    series = [(d, float(v)) for d, v, _ in rows]
    return Datum("Alternative.me Fear and Greed", "https://alternative.me/crypto/fear-and-greed-index/", {
        "scale": "0 = extreme fear, 25 = fear, 50 = neutral, 75 = greed, 100 = extreme greed",
        "latest_label": rows[-1][2], "summary": summarize(series, digits=0),
        "last_14_days": [{"date": d, "value": v, "label": label} for d, v, label in rows[-14:]],
        "days_labelled_extreme_fear_in_last_30": sum(1 for _, _, label in rows[-30:] if label == "Extreme Fear"),
        "series": points(series[-400:], 0)})
