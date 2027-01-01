"""The week's scan: a fixed list of behavioural signals for every stored week, and how far this week is from usual.

Plain counting, no model. The letter's agent reads it first: a signal far from its own history is a
candidate for the week's finding, and a week with none says so. "Usual" is the median of the earlier full
weeks; the distance is in robust standard deviations (the median absolute deviation times 1.4826), so one
wild week does not hide the next.
"""
from __future__ import annotations

import statistics
from typing import Any

from app.crowd.record import Record

MIN_WEEKS = 4          # earlier full weeks needed before a distance means anything

_CHOSEN = "source = 'chosen' AND asleep = 0"
# name -> (what it measures, unit, SQL giving week_start and value for Bitcoin's crowd)
SIGNALS: dict[str, tuple[str, str, str]] = {
    "largest_daily_move": ("the largest daily price move the crowd saw", "%",
                           "SELECT week_start, MAX(ABS(change_24h_pct)) v FROM days WHERE coin='BTC' GROUP BY 1"),
    "read_bearish": ("people-days read as bearish", "% of readings",
                     "SELECT week_start, 100.0*AVG(COALESCE(read='bearish',0)) v FROM people WHERE coin='BTC' AND asleep=0 GROUP BY 1"),
    "bearish_then_sold": ("bearish readings followed by a chosen sale", "% of bearish readings",
                          f"SELECT week_start, 100.0*AVG(action='SELL') v FROM people WHERE coin='BTC' AND read='bearish' AND {_CHOSEN} GROUP BY 1"),
    "bought_while_bearish": ("chosen purchases made by someone who had read the day as bearish", "% of chosen purchases",
                             f"SELECT week_start, 100.0*AVG(read='bearish') v FROM people WHERE coin='BTC' AND action='BUY' AND {_CHOSEN} GROUP BY 1"),
    "bought_naming_another": ("chosen buying, in dollars, whose journal names another member", "% of chosen buying",
                              f"SELECT week_start, 100.0*SUM(order_usd*(n_named>0))/SUM(order_usd) v FROM people WHERE coin='BTC' AND action='BUY' AND {_CHOSEN} GROUP BY 1"),
    "sold_by_standing_order": ("selling done by standing orders, not decisions", "% of dollars sold",
                               "SELECT week_start, 100.0*SUM(order_sell_usd)/NULLIF(SUM(sell_usd),0) v FROM days WHERE coin='BTC' GROUP BY 1"),
    "sat_still": ("people-days that ended in no trade", "% of people awake",
                  "SELECT week_start, 100.0*AVG(action='HOLD') v FROM people WHERE coin='BTC' AND asleep=0 GROUP BY 1"),
    "groups_cancelled_out": ("net flow of one temperament cancelled by another's", "% of net flows",
                             "SELECT week_start, 100.0*(1-ABS(SUM(n))/NULLIF(SUM(ABS(n)),0)) v FROM (SELECT week_start, temperament, "
                             "SUM(CASE action WHEN 'BUY' THEN order_usd WHEN 'SELL' THEN -order_usd ELSE 0 END) n FROM people "
                             "WHERE coin='BTC' GROUP BY 1,2) GROUP BY 1"),
    "largest_mood_change": ("the largest day-to-day change in how many read the day as bearish", "people",
                            "SELECT week_start, MAX(ABS(d)) v FROM (SELECT week_start, read_bearish - LAG(read_bearish) OVER "
                            "(PARTITION BY week_start ORDER BY date) d FROM days WHERE coin='BTC') GROUP BY 1"),
    "cash_change": ("change in the crowd's cash share over the week", "points",
                    "SELECT week_start, 100.0*(MAX(CASE WHEN r=n THEN cash_share END)-MAX(CASE WHEN r=1 THEN cash_share END)) v FROM "
                    "(SELECT week_start, cash_share, ROW_NUMBER() OVER (PARTITION BY week_start ORDER BY date) r, "
                    "COUNT(*) OVER (PARTITION BY week_start) n FROM days WHERE coin='BTC') GROUP BY 1"),
    "sold_at_a_loss": ("chosen sales made below the person's average cost", "% of chosen sales",
                       f"SELECT week_start, 100.0*AVG(pnl_pct<0) v FROM people WHERE coin='BTC' AND action='SELL' AND {_CHOSEN} GROUP BY 1"),
    "one_group_did_it": ("the largest temperament's share of all dollars traded by choice", "% of chosen dollars",
                         f"SELECT week_start, 100.0*MAX(u)/NULLIF(SUM(u),0) v FROM (SELECT week_start, temperament, SUM(order_usd) u FROM people "
                         f"WHERE coin='BTC' AND action<>'HOLD' AND {_CHOSEN} GROUP BY 1,2) GROUP BY 1"),
}


def _distance(value: float, earlier: list[float]) -> float | None:
    if len(earlier) < MIN_WEEKS:
        return None
    middle = statistics.median(earlier)
    spread = statistics.median(abs(x - middle) for x in earlier) * 1.4826
    return round((value - middle) / spread, 1) if spread else None


def scan(record: Record, start: str) -> dict[str, Any]:
    """Every signal for the week starting ``start`` beside the earlier full weeks, furthest from usual first."""
    _, weeks, _ = record.query("SELECT week_start, COUNT(*) n FROM days WHERE coin='BTC' GROUP BY 1 HAVING n = 7 ORDER BY 1")
    full = [w["week_start"] for w in weeks if w["week_start"] <= start]
    rows = []
    for name, (what, unit, sql) in SIGNALS.items():
        values = {r["week_start"]: r["v"] for r in record.query(sql)[1] if r["v"] is not None}
        if start not in values:
            continue
        earlier = [values[w] for w in full if w < start and w in values]
        rows.append({"signal": name, "what": what, "unit": unit, "this_week": round(values[start], 1),
                     "usual": round(statistics.median(earlier), 1) if earlier else None,
                     "range": [round(min(earlier), 1), round(max(earlier), 1)] if earlier else None,
                     "distance": _distance(values[start], earlier)})
    rows.sort(key=lambda r: -abs(r["distance"] or 0))
    return {"week_start": start, "n_earlier_weeks": len([w for w in full if w < start]), "signals": rows,
            "how_to_read": "distance is how far this week is from the median of the earlier weeks, in robust standard "
                           "deviations; about 3 or more is unusual. With about a dozen weeks it is a pointer, not a test."}
