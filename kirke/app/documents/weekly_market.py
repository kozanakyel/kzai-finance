"""Two aligned BTC series for the opening of a research letter."""
from datetime import date, timedelta
from math import isfinite


def _number(value):
    return value if type(value) in (int, float) and isfinite(value) else None


def _net(split, group):
    row = split.get(group) or {}
    buy, sell = (_number(row.get(k)) for k in ("buy_usd", "sell_usd"))
    return buy - sell if buy is not None and sell is not None else None


def market_panel(days: list[dict], start: date, end: date) -> list[dict]:
    if (end - start).days != 6:
        return []
    by_date = {day["run"]["simulation_date"]: day for day in days}
    rows = []
    for i in range(7):
        day = start + timedelta(days=i)
        raw = by_date.get(day.isoformat(), {})
        split = raw.get("flow_split") or {}
        rows.append(dict(day=day.strftime("%d"), x=44 + i * 80,
                         close=_number(raw.get("run", {}).get("close")),
                         own=_net(split, "own"), automatic=_net(split, "automatic")))
    prices = [r["close"] for r in rows if r["close"] is not None]
    if not prices:
        return []
    low, high = min(prices), max(prices)
    limit = max([1] + [abs(r[k]) for r in rows for k in ("own", "automatic") if r[k] is not None])
    for row in rows:
        close = row["close"]
        if close is not None:
            row["y"] = 68 if low == high else round(98 - 60 * (close - low) / (high - low), 2)
        row["bars"] = []
        for key, dx, color in (("own", -17, "#006d67"), ("automatic", 2, "#b44928")):
            net = row[key]
            height = round(54 * abs(net) / limit, 2) if net is not None else None
            row["bars"].append(dict(x=row["x"] + dx, color=color, height=height,
                                    top=202 - height if net and net > 0 else 202))
    return rows
