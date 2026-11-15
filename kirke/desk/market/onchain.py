"""On-chain money: total stablecoin supply and its recent change."""
from __future__ import annotations

from datetime import datetime, timezone

from desk.evidence.log import Datum
from desk.infra import http
from desk.shared.errors import ExternalAPIError


async def get_stablecoin_flows() -> Datum:
    """Total stablecoin supply in USD and how much it changed over 1, 7 and 30 days.
    Rising supply means capital is entering crypto."""
    rows = await http.get_json("https://stablecoins.llama.fi/stablecoincharts/all", timeout_s=40.0)

    def supply(back: int) -> float | None:
        if len(rows) <= back:
            return None
        return (rows[-1 - back].get("totalCirculatingUSD") or {}).get("peggedUSD")

    current = supply(0)
    if current is None:
        raise ExternalAPIError("DefiLlama returned no stablecoin data")

    def change(back: int) -> int | None:
        previous = supply(back)
        return None if previous is None else round(current - previous)

    return Datum("DefiLlama", "https://defillama.com/stablecoins", {
        "date": datetime.fromtimestamp(int(rows[-1]["date"]), tz=timezone.utc).date().isoformat(),
        "total_usd": round(current), "change_1d_usd": change(1), "change_7d_usd": change(7),
        "change_30d_usd": change(30)})
