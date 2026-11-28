"""Arithmetic over KZAI days. Every figure of the crowd pages comes from here, never from a model.

Each function takes days as the API returned them (``kzai_days`` payloads, oldest first) and
returns plain rows. Nothing here names one person: people are grouped by temperament. Windows are
inclusive (``start <= day <= end``) and take dates or ``YYYY-MM-DD`` strings.

Forward moves ("the next day", "3 days later", "7 days later") are measured here from the closes
KZAI stored with each day, from one stored day to the next. KZAI's own scorecard measures the next
day from its price table, so the two can differ by a few hundredths of a percent; the scorecard's
own figure is used wherever a call is judged right or wrong.
"""
from __future__ import annotations

import math
from collections import Counter, defaultdict
from datetime import date
from typing import Any

from app.kzai.days import day_row
from app.kzai.temperaments import TEMPERAMENTS, scrub, temperament_of

PATTERNS = ("dumped_red", "chased_green", "followed_leader", "stopped_out", "round_trip")
SELL_SOURCES = ("stop_loss", "take_profit", "rebalance", "other_standing_order", "own_decision")
BUY_SOURCES = ("own_decision", "dca", "rebalance", "other_standing_order")
MOODS = ("confident", "neutral", "anxious", "regretful", "burned")
READS = ("bearish", "bullish", "unclear", "no_read")
HORIZONS = {"next_day_pct": 1, "next_3d_pct": 3, "next_7d_pct": 7}


def _day(d: dict[str, Any]) -> str:
    return d["run"]["simulation_date"]


def _in(days: list[dict[str, Any]], start: date | str, end: date | str) -> list[dict[str, Any]]:
    lo, hi = str(start), str(end)
    return [d for d in days if lo <= _day(d) <= hi]


def _r(value: float | None, digits: int = 2) -> float | None:
    return None if value is None else round(value, digits)


def _pct(part: float, whole: float) -> float | None:
    return round(part / whole * 100, 1) if whole else None


def forward_moves(days: list[dict[str, Any]]) -> dict[str, dict[str, float | None]]:
    """For each stored day: the move of the stored close 1, 3 and 7 stored days later, in percent."""
    closes = [(_day(d), d["run"].get("close")) for d in days]
    out: dict[str, dict[str, float | None]] = {}
    for i, (day, close) in enumerate(closes):
        row: dict[str, float | None] = {}
        for key, h in HORIZONS.items():
            later = closes[i + h][1] if i + h < len(closes) else None
            row[key] = round((later / close - 1) * 100, 2) if later and close else None
        out[day] = row
    return out


def said_vs_did(days: list[dict[str, Any]], start: date | str, end: date | str) -> list[dict[str, Any]]:
    """Per day: how many read the day bearish or bullish, and how many sold or bought."""
    rows = []
    for row in (day_row(d) for d in _in(days, start, end)):
        rows.append({k: row[k] for k in ("date", "mode", "close", "change_24h_pct", "verdict", "read_bearish",
                                         "read_bullish", "sellers", "buyers", "holders", "asleep", "n_people")})
    return rows


def said_vs_did_by_temperament(days: list[dict[str, Any]], start: date | str, end: date | str) -> dict[str, Any]:
    """Over the window, by temperament: person-days by how they read the day and what they did,
    and the gaps between the two (bought while reading the day bearish, and so on)."""
    window = _in(days, start, end)
    counts: dict[str, Counter] = {t: Counter() for t in TEMPERAMENTS}
    for day in window:
        for p in day.get("people") or []:
            c = counts.setdefault(p.get("archetype"), Counter())
            read = p.get("read") or "no_read"
            action = {"BUY": "bought", "SELL": "sold"}.get(str(p.get("action") or "").upper(), "held")
            c["person_days"] += 1
            c[f"read_{read}"] += 1
            c[action] += 1
            if read in ("bearish", "bullish"):
                c[f"{action}_while_reading_{read}"] += 1
    keys = ("person_days", *[f"read_{r}" for r in READS], "bought", "sold", "held", "bought_while_reading_bearish",
            "held_while_reading_bearish", "sold_while_reading_bearish", "sold_while_reading_bullish",
            "bought_while_reading_bullish")
    rows = [{"temperament": t, **{k: int(c.get(k, 0)) for k in keys}} for t, c in counts.items() if c]
    total = Counter()
    for row in rows:
        total.update({k: row[k] for k in keys})
    return {"start": str(start), "end": str(end), "n_days": len(window), "temperaments": rows,
            "crowd": {k: int(total.get(k, 0)) for k in keys}}


def net_flow_by_day(days: list[dict[str, Any]], start: date | str, end: date | str) -> dict[str, Any]:
    """Per day: dollars bought, dollars sold and the difference."""
    rows = [{k: r[k] for k in ("date", "mode", "buy_usd", "sell_usd", "net_flow_usd", "verdict")}
            for r in (day_row(d) for d in _in(days, start, end))]
    days_out = sum(1 for r in rows if (r["net_flow_usd"] or 0) < 0)
    days_in = sum(1 for r in rows if (r["net_flow_usd"] or 0) > 0)
    return {"days": rows, "n_days": len(rows), "n_days_net_out": days_out, "n_days_net_in": days_in,
            "total_net_flow_usd": round(sum(r["net_flow_usd"] or 0 for r in rows), 2)}


def flow_by_temperament(days: list[dict[str, Any]], start: date | str, end: date | str) -> dict[str, Any]:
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


def _sell_kind(person: dict[str, Any]) -> str:
    trigger = str(person.get("trigger") or "").lower()
    if trigger in ("", "judgement", "none") and person.get("order_source") not in ("reflex", "schedule"):
        return "own_decision"
    if "stop" in trigger:
        return "stop_loss"
    if "take_profit" in trigger or "target" in trigger:
        return "take_profit"
    if "rebalance" in trigger:
        return "rebalance"
    return "other_standing_order"


def _buy_kind(person: dict[str, Any]) -> str:
    trigger = str(person.get("trigger") or "").lower()
    if trigger in ("", "judgement", "none") and person.get("order_source") not in ("reflex", "schedule"):
        return "own_decision"
    if trigger == "dca" or person.get("order_source") == "schedule":
        return "dca"
    if "rebalance" in trigger:
        return "rebalance"
    return "other_standing_order"


ORDER_KINDS = ("own_decision", "rule", "schedule")


def order_kind(person: dict[str, Any]) -> str | None:
    """Who placed one person's order, read as ``sell_source`` reads it: ``own_decision``, a ``rule``
    (a standing order that fired by itself: stop-loss, take-profit, rebalancing band, dip buy) or the
    ``schedule`` (a DCA buy). ``None`` when the person placed no order."""
    action = str(person.get("action") or "").upper()
    if action not in ("BUY", "SELL") or not abs(person.get("order_usd") or 0):
        return None
    if person.get("order_source") == "schedule":
        return "schedule"
    kind = _buy_kind(person) if action == "BUY" else _sell_kind(person)
    return {"own_decision": "own_decision", "dca": "schedule"}.get(kind, "rule")


def sell_source(days: list[dict[str, Any]], start: date | str, end: date | str) -> dict[str, Any]:
    """Where the selling came from: standing orders that fired by themselves (stop-loss, take-profit,
    rebalancing bands) against the crowd's own choices that day. By day, by temperament and in total,
    in dollars and in orders. The buying side is split the same way (own decisions, scheduled DCA buys,
    rebalancing) for comparison."""
    window = _in(days, start, end)
    by_day, by_temp = [], {t: defaultdict(float) for t in TEMPERAMENTS}
    total_usd, total_orders = defaultdict(float), Counter()
    buy_usd, buy_orders = defaultdict(float), Counter()
    for day in window:
        run = day["run"]
        usd, orders = defaultdict(float), Counter()
        for p in day.get("people") or []:
            action = str(p.get("action") or "").upper()
            amount = abs(p.get("order_usd") or 0)
            if action == "SELL" and amount:
                kind = _sell_kind(p)
                usd[kind] += amount
                orders[kind] += 1
                bucket = by_temp.setdefault(p.get("archetype"), defaultdict(float))
                bucket[f"{kind}_usd"] += amount
                bucket[f"{kind}_orders"] += 1
            elif action == "BUY" and amount:
                kind = _buy_kind(p)
                buy_usd[kind] += amount
                buy_orders[kind] += 1
        sold = sum(usd.values())
        standing = sold - usd["own_decision"]
        by_day.append({"date": _day(day), "mode": run.get("mode"), "sell_usd": _r(run.get("sell_usd")),
                       "sellers": run.get("heads_sell"),
                       "usd": {k: round(usd[k], 2) for k in SELL_SOURCES if usd[k]},
                       "orders": {k: orders[k] for k in SELL_SOURCES if orders[k]},
                       "standing_order_usd": round(standing, 2), "standing_order_share_pct": _pct(standing, sold)})
        for k in SELL_SOURCES:
            total_usd[k] += usd[k]
            total_orders[k] += orders[k]
    sold = sum(total_usd.values())
    standing = sold - total_usd["own_decision"]
    temperaments = []
    for t, v in by_temp.items():
        if not any(v.values()):
            continue
        t_sold = sum(v[f"{k}_usd"] for k in SELL_SOURCES)
        temperaments.append({"temperament": t, "sell_usd": round(t_sold, 2),
                             "usd": {k: round(v[f"{k}_usd"], 2) for k in SELL_SOURCES if v[f"{k}_usd"]},
                             "orders": {k: int(v[f"{k}_orders"]) for k in SELL_SOURCES if v[f"{k}_orders"]},
                             "standing_order_share_pct": _pct(t_sold - v["own_decision_usd"], t_sold)})
    temperaments.sort(key=lambda r: -r["sell_usd"])
    return {
        "start": str(start), "end": str(end), "n_days": len(window),
        "note": "Standing orders fire by themselves at a price the person set earlier (stop-loss, take-profit, "
                "rebalancing band); own decisions are the sales people chose that day.",
        "sell_usd": round(sold, 2), "sell_usd_by_source": {k: round(total_usd[k], 2) for k in SELL_SOURCES},
        "sell_orders_by_source": {k: total_orders[k] for k in SELL_SOURCES},
        "standing_order_usd": round(standing, 2), "standing_order_share_pct": _pct(standing, sold),
        "stop_loss_share_pct": _pct(total_usd["stop_loss"], sold),
        "buy_usd_by_source": {k: round(buy_usd[k], 2) for k in BUY_SOURCES},
        "buy_orders_by_source": {k: buy_orders[k] for k in BUY_SOURCES},
        "by_temperament": temperaments, "days": by_day,
    }


def week_totals(days: list[dict[str, Any]], start: date | str, end: date | str) -> dict[str, Any]:
    """The window in totals: dollars bought, sold and net, the crowd's equity and the price it saw
    from the close before the window to its last close, the verdicts, how much of the selling
    standing orders did, and the share of the crowd's money held in cash each day."""
    window = _in(days, start, end)
    if not window:
        return {"start": str(start), "end": str(end), "n_days": 0, "note": "no stored KZAI day in this window"}
    before = [d for d in days if _day(d) < str(start)]
    base, last = (before[-1] if before else window[0]), window[-1]
    runs = [d["run"] for d in window]
    eq0, eq1 = base["run"].get("crowd_equity_usd"), last["run"].get("crowd_equity_usd")
    close0, close1 = base["run"].get("close"), last["run"].get("close")
    deposits = sum(r.get("deposits_usd") or 0 for r in runs)
    sells = sell_source(days, start, end)
    flows = [(r["simulation_date"], r.get("net_flow_usd") or 0) for r in runs]
    cash = {_day(d): (d.get("rule_check") or {}).get("cash_share") for d in window}
    return {
        "start": str(start), "end": str(end), "n_days": len(window), "first_day": _day(window[0]), "last_day": _day(last),
        "modes": dict(Counter(r.get("mode") for r in runs)),
        "buy_usd": round(sum(r.get("buy_usd") or 0 for r in runs), 2),
        "sell_usd": round(sum(r.get("sell_usd") or 0 for r in runs), 2),
        "net_flow_usd": round(sum(v for _, v in flows), 2),
        "n_days_net_in": sum(1 for _, v in flows if v > 0), "n_days_net_out": sum(1 for _, v in flows if v < 0),
        "biggest_net_buying_day": max(flows, key=lambda p: p[1])[0] if flows else None,
        "biggest_net_selling_day": min(flows, key=lambda p: p[1])[0] if flows else None,
        "measured_from": _day(base) + (" (the close before the window)" if before else " (the window's first close)"),
        "crowd_equity_usd": {"from": _r(eq0), "to": _r(eq1)},
        "crowd_equity_change_pct": round((eq1 / eq0 - 1) * 100, 2) if eq0 and eq1 else None,
        "deposits_usd": round(deposits, 2),
        "crowd_equity_change_without_deposits_pct": round(((eq1 - deposits) / eq0 - 1) * 100, 2) if eq0 and eq1 else None,
        "btc_close_the_crowd_saw": {"from": close0, "to": close1},
        "btc_change_pct": round((close1 / close0 - 1) * 100, 2) if close0 and close1 else None,
        "verdicts": {r["simulation_date"]: r.get("verdict") for r in runs},
        "verdict_counts": dict(Counter(r.get("verdict") for r in runs)),
        "stop_loss_usd": sells["sell_usd_by_source"]["stop_loss"], "stop_loss_orders": sells["sell_orders_by_source"]["stop_loss"],
        "stop_loss_share_of_selling_pct": sells["stop_loss_share_pct"],
        "standing_order_share_of_selling_pct": sells["standing_order_share_pct"],
        "cash_share_of_equity": cash if any(v is not None for v in cash.values()) else None,
    }


def traces_of_day(story: dict[str, Any]) -> dict[str, Any]:
    """The day's ledger patterns as counts, with the temperaments behind each pattern.
    ``story`` is the story view (``app.kzai.views.story_view``)."""
    counts = {p: int((story.get("counts") or {}).get(p) or 0) for p in PATTERNS}
    who: dict[str, Counter] = defaultdict(Counter)
    for tag in story.get("tags") or []:
        who[tag.get("pattern")][tag.get("temperament")] += 1
    return {"date": story.get("date"), "move_pct": story.get("move_pct"), "candle_pct": story.get("candle_pct"),
            "counts": counts, "by_temperament": {p: dict(c) for p, c in who.items()}, "copied": story.get("copied")}


def patterns_over(days: list[dict[str, Any]], start: date | str, end: date | str) -> dict[str, Any]:
    """The ledger patterns of every stored day in the window, summed: counts and the temperaments behind them."""
    window = _in(days, start, end)
    counts, who = Counter(), defaultdict(Counter)
    for day in window:
        story = (day["run"].get("payload") or {}).get("day_story") or {}
        counts.update({p: int((story.get("counts") or {}).get(p) or 0) for p in PATTERNS})
        for tag in story.get("tags") or []:
            who[tag.get("pattern")][tag.get("archetype")] += 1
    return {"start": str(start), "end": str(end), "n_days": len(window), "counts": {p: counts[p] for p in PATTERNS},
            "by_temperament": {p: dict(c) for p, c in who.items()}}


def themes_named(days: list[dict[str, Any]], start: date | str, end: date | str, words: list[str]) -> dict[str, Any]:
    """Per day: how many people named a theme (any of ``words``, case-insensitive) in their journal, their
    read of the day or the evidence they quoted, and what those people did. Only counts leave: the words
    themselves stay private."""
    needles = [w.strip().lower() for w in words if w and w.strip()]
    rows, total, who = [], Counter(), Counter()
    for day in _in(days, start, end):
        hits = []
        for p in day.get("people") or []:
            text = " ".join([str(p.get("journal") or ""), str(p.get("read_note") or ""),
                             " ".join(str(e.get("quote") or "") for e in p.get("evidence") or [] if isinstance(e, dict))]).lower()
            if any(n in text for n in needles):
                hits.append(p)
        actions = Counter({"BUY": "bought", "SELL": "sold"}.get(str(p.get("action") or "").upper(), "held") for p in hits)
        temperaments = Counter(p.get("archetype") for p in hits)
        rows.append({"date": _day(day), "mode": day["run"].get("mode"), "people": len(hits), "n_people": len(day.get("people") or []),
                     "bought": actions["bought"], "sold": actions["sold"], "held": actions["held"],
                     "by_temperament": dict(temperaments)})
        total.update(actions)
        who.update(temperaments)
    return {"words": needles, "start": str(start), "end": str(end), "n_days": len(rows),
            "person_days_naming_it": sum(r["people"] for r in rows), "of_them_bought": total["bought"],
            "of_them_sold": total["sold"], "of_them_held": total["held"], "by_temperament": dict(who), "days": rows}


def messages_with_actions(day: dict[str, Any], kind: str | None = None) -> list[dict[str, Any]]:
    """A stored day's messages with the sender's temperament, what the sender did and how they read the
    day: anonymous, codes removed from the text."""
    people ={p.get("code"): p for p in day.get("people") or []}
    rows = []
    for m in day.get("messages") or []:
        if kind and m.get("kind") != kind:
            continue
        sender = people.get(m.get("from")) or {}
        to = m.get("to")
        person = temperament_of(to)
        rows.append({"round": m.get("round"), "kind": m.get("kind"), "from": temperament_of(m.get("from")),
                     "from_did": {"BUY": "bought", "SELL": "sold"}.get(str(sender.get("action") or "").upper(), "held"),
                     "from_read": sender.get("read"), "to": person or (scrub(str(to)) if to else None),
                     "to_kind": "person" if person else ("channel" if to else None), "text": scrub(m.get("text"))})
    return rows


def mood_by_day(days: list[dict[str, Any]], start: date | str, end: date | str) -> list[dict[str, Any]]:
    """Per day: how many people felt each mood, and the average unrealized result of those holding coins."""
    rows = []
    for day in _in(days, start, end):
        people = day.get("people") or []
        holders = [p["pnl_pct"] for p in people if p.get("pnl_pct") is not None]
        moods = Counter(p.get("mood") for p in people)
        rows.append({"date": _day(day), **{m: moods.get(m, 0) for m in MOODS},
                     "people_holding_coins": len(holders),
                     "avg_unrealized_pnl_pct_of_holders": round(sum(holders) / len(holders), 2) if holders else None})
    return rows


def scorecard_calls(scorecard: dict[str, Any], days: list[dict[str, Any]], start: date | str | None = None,
                    end: date | str | None = None) -> dict[str, Any]:
    """The live crowd's calls (bullish or bearish days) inside the window, with KZAI's own verdict on
    each (right when the next close moved the same way) and the moves 3 and 7 stored days later.
    ``scorecard`` is the scorecard view (``app.kzai.views.scorecard_view``)."""
    live = scorecard.get("live_crowd") or {}
    fwd = forward_moves(days)
    lo, hi = str(start or "0000"), str(end or "9999")
    rows = []
    for call in live.get("calls") or []:
        if not lo <= call["date"] <= hi:
            continue
        after = fwd.get(call["date"], {})
        rows.append({"date": call["date"], "mode": call.get("mode"), "verdict": call.get("verdict"),
                     "day_move_pct": call.get("day_move_pct"), "next_day_pct": call.get("next_move_pct"),
                     "outcome": "right" if call.get("hit") else ("wrong" if call.get("hit") is False else "waiting"),
                     "next_3d_pct": after.get("next_3d_pct"), "next_7d_pct": after.get("next_7d_pct")})

    def side(name: str) -> dict[str, Any]:
        mine = [r for r in rows if r["verdict"] == name]
        week = [r for r in mine if r["next_7d_pct"] is not None]
        return {"n": len(mine), "right": sum(r["outcome"] == "right" for r in mine),
                "wrong": sum(r["outcome"] == "wrong" for r in mine), "n_with_7d": len(week),
                "price_higher_7d_later": sum(r["next_7d_pct"] > 0 for r in week)}

    judged = [r for r in rows if r["outcome"] != "waiting"]
    right = sum(r["outcome"] == "right" for r in judged)
    return {"how_scored": scorecard.get("how_scored"), "population": live.get("population_id"),
            "window": f"{rows[0]['date']} to {rows[-1]['date']}" if rows else None,
            "n_calls": len(rows), "n_right": right, "n_wrong": len(judged) - right,
            "hit_rate_pct": _pct(right, len(judged)), "bullish": side("bullish"), "bearish": side("bearish"),
            "wrong_days": [r["date"] for r in rows if r["outcome"] == "wrong"],
            "whole_record": {k: live.get(k) for k in ("first_day", "last_day", "days_scored", "mode_counts", "calls",
                                                      "directional", "neutral", "money", "hit_rate_pct")},
            "calls": rows}


def _features(row: dict[str, Any]) -> list[float | None]:
    n = row.get("n_people") or 0
    equity = row.get("crowd_equity_usd") or 0
    return [row.get("change_7d_pct"), row.get("rsi"), (row["read_bearish"] / n) if n and row.get("read_bearish") is not None else None,
            (row["net_flow_usd"] / equity * 100) if equity and row.get("net_flow_usd") is not None else None]


def similar_days(days: list[dict[str, Any]], *, focus: date | str, max_change_7d_pct: float | None = None,
                 min_change_7d_pct: float | None = None, max_rsi: float | None = None,
                 min_rsi: float | None = None, max_change_24h_pct: float | None = None,
                 min_change_24h_pct: float | None = None, min_read_bearish: int | None = None,
                 max_read_bearish: int | None = None, min_read_bullish: int | None = None,
                 verdict: str | None = None, nearest: int | None = None, horizon_days: int = 7) -> dict[str, Any]:
    """Days in the record like the focus day, and what the crowd and the price did after them.

    Either a condition (bounds on the 7-day and 24-hour move, RSI, how many read the day bearish or
    bullish, the verdict) picks every stored day that meets it, or, with no condition, the ``nearest``
    (default 6) days to the focus day by its 7-day move, RSI, share reading bearish and net flow as a
    share of equity. The focus day is left out. ``n`` is always reported: the record is short, so a
    small n is a fact to print, not something to hide."""
    rows = [day_row(d) for d in days]
    index = {r["date"]: i for i, r in enumerate(rows)}
    fwd = forward_moves(days)
    focus = str(focus)
    bounds = (("max_change_7d_pct", max_change_7d_pct, "change_7d_pct", lambda v, lim: v <= lim),
              ("min_change_7d_pct", min_change_7d_pct, "change_7d_pct", lambda v, lim: v >= lim),
              ("max_rsi", max_rsi, "rsi", lambda v, lim: v <= lim), ("min_rsi", min_rsi, "rsi", lambda v, lim: v >= lim),
              ("max_change_24h_pct", max_change_24h_pct, "change_24h_pct", lambda v, lim: v <= lim),
              ("min_change_24h_pct", min_change_24h_pct, "change_24h_pct", lambda v, lim: v >= lim),
              ("min_read_bearish", min_read_bearish, "read_bearish", lambda v, lim: v >= lim),
              ("max_read_bearish", max_read_bearish, "read_bearish", lambda v, lim: v <= lim),
              ("min_read_bullish", min_read_bullish, "read_bullish", lambda v, lim: v >= lim),
              ("verdict", verdict, "verdict", lambda v, lim: v == lim))
    condition = {name: lim for name, lim, _, _ in bounds if lim is not None}
    candidates = [r for r in rows if r["date"] != focus]
    if condition:
        picked = [r for r in candidates if all(lim is None or (r.get(key) is not None and ok(r[key], lim))
                                               for _, lim, key, ok in bounds)]
        method = "condition"
    else:
        k = nearest or 6
        target = next((r for r in rows if r["date"] == focus), rows[-1] if rows else None)
        picked, method = [], f"the {k} nearest days by 7-day move, RSI, share reading bearish and net flow (standardised)"
        if target is not None:
            columns = list(zip(*[_features(r) for r in rows]))
            scales = []
            for col in columns:
                vals = [v for v in col if v is not None]
                mean = sum(vals) / len(vals) if vals else 0.0
                sd = math.sqrt(sum((v - mean) ** 2 for v in vals) / len(vals)) if len(vals) > 1 else 1.0
                scales.append(sd or 1.0)
            goal = _features(target)

            def distance(r: dict[str, Any]) -> float:
                parts = [((a - b) / s) ** 2 for a, b, s in zip(_features(r), goal, scales) if a is not None and b is not None]
                return math.sqrt(sum(parts) / len(parts)) if parts else math.inf

            picked = sorted(candidates, key=distance)[:k]
            picked = sorted(picked, key=lambda r: r["date"])
            condition = {"focus_day": target["date"], "nearest": k}
    matches = []
    for r in picked:
        after = rows[index[r["date"]] + 1: index[r["date"]] + 1 + horizon_days]
        last = after[-1] if after else None
        matches.append({
            "date": r["date"], "mode": r["mode"], "close": r["close"], "change_7d_pct": r["change_7d_pct"],
            "rsi": r["rsi"], "verdict": r["verdict"], "read_bearish": r["read_bearish"], "sellers": r["sellers"],
            "buyers": r["buyers"], "net_flow_usd": r["net_flow_usd"], **fwd.get(r["date"], {}),
            "days_after_in_record": len(after),
            "price_change_after_pct": round((last["close"] / r["close"] - 1) * 100, 2) if last and r["close"] else None,
            "net_flow_after_usd": round(sum(a["net_flow_usd"] or 0 for a in after), 2) if after else None,
            "sell_days_after": sum(1 for a in after if (a["net_flow_usd"] or 0) < 0) if after else None,
        })
    complete = [m for m in matches if m["days_after_in_record"] == horizon_days]
    ups = sum(1 for m in complete if (m["price_change_after_pct"] or 0) > 0)
    nexts = [m for m in matches if m.get("next_day_pct") is not None]
    return {
        "focus_day": focus, "method": method, "condition": condition,
        "horizon_days": horizon_days, "n_days_in_record": len(rows), "n": len(matches),
        "n_with_full_horizon": len(complete), "n_price_higher_after": ups,
        "n_price_lower_after": len(complete) - ups,
        "n_higher_next_day": sum(1 for m in nexts if m["next_day_pct"] > 0), "n_with_next_day": len(nexts),
        "n_crowd_net_sold_after": sum(1 for m in complete if (m["net_flow_after_usd"] or 0) < 0),
        "days": matches,
    }


def crowd_vs_market(days: list[dict[str, Any]], start: date | str, end: date | str,
                    market: list[dict[str, Any]], market_name: str, change: bool = False) -> dict[str, Any]:
    """The crowd's daily net flow beside a market series, day by day, and how often they pointed the same
    way. ``market`` is ``[{"date", "value"}]``; with ``change=True`` the daily change of the series is
    compared (for a price), otherwise its value (for a flow, such as the ETFs' net flow)."""
    flows = net_flow_by_day(days, start, end)["days"]
    values = {r["date"]: r["value"] for r in market if r.get("value") is not None}
    ordered = sorted(values)
    moves = {}
    for i, d in enumerate(ordered):
        if change and i and values[ordered[i - 1]]:
            moves[d] = round((values[d] / values[ordered[i - 1]] - 1) * 100, 3)
        elif not change:
            moves[d] = values[d]
    rows = [{"date": r["date"], "crowd_net_flow_usd": r["net_flow_usd"], market_name: values.get(r["date"]),
             **({f"{market_name}_change_pct": moves.get(r["date"])} if change else {})} for r in flows]
    both = [(r["crowd_net_flow_usd"], moves[r["date"]]) for r in rows
            if r["crowd_net_flow_usd"] and moves.get(r["date"]) not in (None, 0)]
    same = sum(1 for a, b in both if (a > 0) == (b > 0))
    return {"start": str(start), "end": str(end), "market": market_name, "n_days": len(rows),
            "n_days_both_known": len(both), "n_days_same_direction": same,
            "n_days_opposite": len(both) - same, "days": rows}
