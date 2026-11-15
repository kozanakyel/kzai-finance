"""Arithmetic over KZAI days. Every figure of the crowd pages comes from here, never from a model.

Each function takes days as the API returned them (``kzai_days`` payloads, oldest first) and
returns plain rows. Nothing here names one person: people are grouped by temperament.
"""
from __future__ import annotations

from collections import Counter, defaultdict
from datetime import date
from typing import Any

from desk.kzai.days import day_row
from desk.kzai.temperaments import TEMPERAMENTS

PATTERNS = ("dumped_red", "chased_green", "followed_leader", "stopped_out", "round_trip")


def _in(days: list[dict[str, Any]], start: date, end: date) -> list[dict[str, Any]]:
    return [d for d in days if start <= date.fromisoformat(d["run"]["simulation_date"]) <= end]


def said_vs_did(days: list[dict[str, Any]], start: date, end: date) -> list[dict[str, Any]]:
    """Per day: how many read the day bearish or bullish, and how many sold or bought."""
    rows = []
    for row in (day_row(d) for d in _in(days, start, end)):
        rows.append({k: row[k] for k in ("date", "mode", "close", "change_24h_pct", "verdict", "read_bearish",
                                         "read_bullish", "sellers", "buyers", "holders", "asleep", "n_people")})
    return rows


def net_flow_by_day(days: list[dict[str, Any]], start: date, end: date) -> dict[str, Any]:
    """Per day: dollars bought, dollars sold and the difference."""
    rows = [{k: r[k] for k in ("date", "mode", "buy_usd", "sell_usd", "net_flow_usd", "verdict")}
            for r in (day_row(d) for d in _in(days, start, end))]
    days_out = sum(1 for r in rows if (r["net_flow_usd"] or 0) < 0)
    days_in = sum(1 for r in rows if (r["net_flow_usd"] or 0) > 0)
    return {"days": rows, "n_days": len(rows), "n_days_net_out": days_out, "n_days_net_in": days_in,
            "total_net_flow_usd": round(sum(r["net_flow_usd"] or 0 for r in rows), 2)}


def flow_by_temperament(days: list[dict[str, Any]], start: date, end: date) -> dict[str, Any]:
    """Who bought and who sold over the window, by temperament: people-days and dollars."""
    totals: dict[str, dict[str, float]] = {t: defaultdict(float) for t in TEMPERAMENTS}
    window = _in(days, start, end)
    for day in window:
        for flow in ((day["run"].get("payload") or {}).get("cohort_flows") or []):
            bucket = totals.setdefault(flow.get("archetype"), defaultdict(float))
            for key in ("buys", "sells", "holds", "buy_usd", "sell_usd", "net_usd"):
                bucket[key] += flow.get(key) or 0
            bucket["n"] = max(bucket["n"], flow.get("n") or 0)
    rows = [{"temperament": t, "n_people": int(v["n"]), "buys": int(v["buys"]), "sells": int(v["sells"]),
             "holds": int(v["holds"]), "buy_usd": round(v["buy_usd"], 2), "sell_usd": round(v["sell_usd"], 2),
             "net_usd": round(v["net_usd"], 2)} for t, v in totals.items()]
    return {"start": str(start), "end": str(end), "n_days": len(window), "temperaments": rows}


def traces_of_day(story: dict[str, Any]) -> dict[str, Any]:
    """The day's ledger patterns as counts, with the temperaments behind each pattern.
    ``story`` is the story view (``desk.kzai.views.story_view``)."""
    counts = {p: int((story.get("counts") or {}).get(p) or 0) for p in PATTERNS}
    who: dict[str, Counter] = defaultdict(Counter)
    for tag in story.get("tags") or []:
        who[tag.get("pattern")][tag.get("temperament")] += 1
    return {"date": story.get("date"), "move_pct": story.get("move_pct"), "candle_pct": story.get("candle_pct"),
            "counts": counts, "by_temperament": {p: dict(c) for p, c in who.items()}}


def similar_days(days: list[dict[str, Any]], *, focus: date, max_change_7d_pct: float | None = None,
                 min_change_7d_pct: float | None = None, max_rsi: float | None = None,
                 min_rsi: float | None = None, max_change_24h_pct: float | None = None,
                 min_change_24h_pct: float | None = None, horizon_days: int = 7) -> dict[str, Any]:
    """Days in the record that meet a market condition, and what the crowd and the price did
    over the following ``horizon_days``. The focus day is left out. ``n`` is always reported:
    the record is short, so a small n is a fact to print, not something to hide."""
    rows = [day_row(d) for d in days]
    index = {r["date"]: i for i, r in enumerate(rows)}

    def meets(r: dict[str, Any]) -> bool:
        checks = ((max_change_7d_pct, r["change_7d_pct"], lambda v, lim: v <= lim),
                  (min_change_7d_pct, r["change_7d_pct"], lambda v, lim: v >= lim),
                  (max_rsi, r["rsi"], lambda v, lim: v <= lim), (min_rsi, r["rsi"], lambda v, lim: v >= lim),
                  (max_change_24h_pct, r["change_24h_pct"], lambda v, lim: v <= lim),
                  (min_change_24h_pct, r["change_24h_pct"], lambda v, lim: v >= lim))
        return all(lim is None or (val is not None and ok(val, lim)) for lim, val, ok in checks)

    matches = []
    for r in rows:
        if r["date"] == str(focus) or not meets(r):
            continue
        after = rows[index[r["date"]] + 1: index[r["date"]] + 1 + horizon_days]
        last = after[-1] if after else None
        matches.append({
            "date": r["date"], "mode": r["mode"], "close": r["close"], "change_7d_pct": r["change_7d_pct"],
            "rsi": r["rsi"], "verdict": r["verdict"], "sellers": r["sellers"], "buyers": r["buyers"],
            "days_after_in_record": len(after),
            "price_change_after_pct": round((last["close"] / r["close"] - 1) * 100, 2) if last and r["close"] else None,
            "net_flow_after_usd": round(sum(a["net_flow_usd"] or 0 for a in after), 2) if after else None,
            "sell_days_after": sum(1 for a in after if (a["net_flow_usd"] or 0) < 0) if after else None,
        })
    complete = [m for m in matches if m["days_after_in_record"] == horizon_days]
    ups = sum(1 for m in complete if (m["price_change_after_pct"] or 0) > 0)
    return {
        "condition": {k: v for k, v in (("max_change_7d_pct", max_change_7d_pct), ("min_change_7d_pct", min_change_7d_pct),
                                        ("max_rsi", max_rsi), ("min_rsi", min_rsi),
                                        ("max_change_24h_pct", max_change_24h_pct),
                                        ("min_change_24h_pct", min_change_24h_pct)) if v is not None},
        "horizon_days": horizon_days, "n_days_in_record": len(rows), "n": len(matches),
        "n_with_full_horizon": len(complete), "n_price_higher_after": ups,
        "n_price_lower_after": len(complete) - ups,
        "n_crowd_net_sold_after": sum(1 for m in complete if (m["net_flow_after_usd"] or 0) < 0),
        "days": matches,
    }
