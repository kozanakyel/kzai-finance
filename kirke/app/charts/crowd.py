"""The crowd's charts: KZAI's simulated crowd, drawn from the run's stored days.

    price_verdicts       the close with the crowd's daily verdict markers, replay and live split
    said_vs_did          per day: how many read the day bearish (or bullish) against how many sold (or bought)
    net_flow             per day: dollars bought minus dollars sold
    flow_by_temperament  the six temperaments: who bought, who sold
    sell_source          per day: selling by stop-loss and other standing orders against own decisions
    scorecard            every call in the window and what the next close did
    similar_days         days like the focus day and the move after them
    crowd_vs_market      the crowd's net flow beside the price or the spot-ETF flow
    altcoin_crowds       the three crowds' verdicts day by day: Bitcoin, Ethereum, Starknet

Each loader reads the run's KZAI days (``days_of``) and the same sources the crowd desk's tools call,
so a chart shows the desk's numbers; ``similar_days`` draws the desk's own result when it filed one.
Each drawer draws from that data alone, in the brand theme, with no title.
"""
from __future__ import annotations

import asyncio
from datetime import date, timedelta
from typing import TYPE_CHECKING, Any

from matplotlib import pyplot as plt
from matplotlib.patches import Patch

from app.charts import theme
from app.charts.spec import ChartSpec
from app.charts.theme import FAINT, INK, MONO, SEA, SMALL, TERRACOTTA, ChartImage, finish, legend_below, new_figure
from app.crowd import compute
from app.evidence.log import Datum
from app.kzai.public import kzai_public_url
from app.kzai.coins import ALTCOINS, COINS, coin_days, side_by_side
from app.kzai.days import calendar, days_of
from app.kzai.sources import kzai_route
from app.kzai.temperaments import label
from app.shared import fmt

if TYPE_CHECKING:
    from app.runtime.state import RunState

RECORD = "KZAI record, computed by Kirke"


def _in(rows: list[dict[str, Any]], start: date, end: date) -> list[dict[str, Any]]:
    return [r for r in rows if str(start) <= r["date"] <= str(end)]


def _need(rows: list[Any], what: str = "stored KZAI day") -> None:
    if not rows:
        raise ValueError(f"no {what} in this window")


def _date_ticks(axes: plt.Axes, dates: list[str], most: int = 8) -> None:
    """Day labels under the bars, thinned so they never collide, always naming the last day."""
    step = max(1, -(-len(dates) // most))
    picks = sorted(range(len(dates) - 1, -1, -step))
    axes.set_xticks(picks, [fmt.day_month(dates[i]) for i in picks])


def _pct(value: float) -> str:
    return "0.0%" if abs(value) < 0.05 else fmt.pct(value, 1)


# --- price_verdicts ---


async def load_price_verdicts(state: "RunState", start: date, end: date, variant: str | None) -> Datum:
    rows = _in(calendar(await days_of(state)), start, end)
    _need(rows)
    days = [{k: r[k] for k in ("date", "mode", "close", "verdict")} for r in rows]
    counts = {v: sum(1 for r in rows if r["verdict"] == v) for v in ("bullish", "bearish", "neutral")}
    first_live = next((r["date"] for r in rows if r["mode"] == "live"), None)
    return Datum(f"{RECORD}: the close and the crowd's verdict each day", kzai_public_url("record"),
                 {"days": days, "first_live_day": first_live, "summary": {
                     "from": rows[0]["date"], "to": rows[-1]["date"], "first_close": rows[0]["close"],
                     "last_close": rows[-1]["close"], "n_bullish": counts["bullish"], "n_bearish": counts["bearish"],
                     "n_neutral": counts["neutral"], "first_live_day": first_live}}, kind="crowd.price_verdicts")


def draw_price_verdicts(data: dict[str, Any], start: date, end: date, variant: str | None) -> ChartImage:
    rows = data["days"]
    _need(rows)
    xs = list(range(len(rows)))
    closes = [r["close"] for r in rows]
    figure, axes = new_figure(2.6)
    with plt.rc_context(theme.RC):
        low, high = min(closes), max(closes)
        pad = (high - low) * 0.16 or 1.0
        for level in (high, low):
            axes.axhline(level, color=theme.TRACK, linewidth=0.8, zorder=1)
        axes.plot(xs, closes, color=INK, linewidth=1.9, solid_capstyle="round", solid_joinstyle="round", zorder=3)
        offset = (high - low) * 0.085 or 0.5
        bullish = [(x, c + offset) for x, c, r in zip(xs, closes, rows) if r["verdict"] == "bullish"]
        bearish = [(x, c - offset) for x, c, r in zip(xs, closes, rows) if r["verdict"] == "bearish"]
        up = axes.scatter(*zip(*bullish), marker="^", s=58, color=SEA, edgecolors=theme.PAPER, linewidths=0.7, zorder=4) \
            if bullish else axes.scatter([], [], marker="^", s=58, color=SEA)
        down = axes.scatter(*zip(*bearish), marker="v", s=58, color=TERRACOTTA, edgecolors=theme.PAPER, linewidths=0.7,
                            zorder=4) if bearish else axes.scatter([], [], marker="v", s=58, color=TERRACOTTA)
        first_live = next((i for i, r in enumerate(rows) if r["mode"] == "live"), None)
        if first_live not in (None, 0):
            boundary = first_live - 0.5
            axes.axvline(boundary, color=FAINT, linewidth=0.8, linestyle=(0, (3, 3)), zorder=2)
            axes.text(boundary - 0.5, high + pad * 0.72, "replay", ha="right", va="center", color=FAINT, fontsize=SMALL)
            axes.text(boundary + 0.5, high + pad * 0.72, "live", ha="left", va="center", color=FAINT, fontsize=SMALL)
        axes.scatter([xs[-1]], [closes[-1]], s=46, color=INK, edgecolors=theme.PAPER, linewidths=1.4, zorder=5)
        axes.annotate(fmt.compact_price(closes[-1]), (xs[-1], closes[-1]), xytext=(-5, -17),
                      textcoords="offset points", ha="right", fontsize=SMALL, family=MONO, weight=500)
        axes.set_ylim(low - pad, high + pad)
        axes.set_xlim(-0.8, len(rows) - 0.2)
        axes.set_yticks([low, high], [fmt.compact_price(low), fmt.compact_price(high)], family=MONO, weight=500)
        axes.set_xticks([xs[0], xs[-1]], [fmt.day_month(rows[0]["date"]), fmt.day_month(rows[-1]["date"])])
        for tick, align in zip(axes.get_xticklabels(), ("left", "right")):
            tick.set_ha(align)
        blank = axes.scatter([], [], s=0)
        legend_below(figure, [(up, "bullish verdict"), (down, "bearish verdict"), (blank, "neutral days unmarked")], ncol=3)
    return finish(figure, "price_verdicts")


# --- said_vs_did ---


async def load_said_vs_did(state: "RunState", start: date, end: date, variant: str | None) -> Datum:
    rows = compute.said_vs_did(await days_of(state), start, end)
    _need(rows)
    side = variant if variant in ("bearish", "bullish") else (
        "bearish" if sum(r["read_bearish"] or 0 for r in rows) >= sum(r["read_bullish"] or 0 for r in rows) else "bullish")
    said, did = ("read_bearish", "sellers") if side == "bearish" else ("read_bullish", "buyers")
    return Datum(f"{RECORD}: how many read the day {side} and how many {'sold' if side == 'bearish' else 'bought'}",
                 kzai_public_url("record"), {"side": side, "start": str(start), "end": str(end), "days": rows, "summary": {
                     "side": side, "n_days": len(rows), f"person_days_read_{side}": sum(r[said] or 0 for r in rows),
                     f"person_days_{'sold' if side == 'bearish' else 'bought'}": sum(r[did] or 0 for r in rows)}},
                 kind="crowd.said_vs_did")


def draw_said_vs_did(data: dict[str, Any], start: date, end: date, variant: str | None) -> ChartImage:
    rows, side = data["days"], data["side"]
    _need(rows)
    said_key, did_key = ("read_bearish", "sellers") if side == "bearish" else ("read_bullish", "buyers")
    said = [r[said_key] or 0 for r in rows]
    did = [r[did_key] or 0 for r in rows]
    figure, axes = new_figure(2.3)
    with plt.rc_context(theme.RC):
        width = 0.3 if len(rows) <= 21 else 0.38
        xs = list(range(len(rows)))
        bars_said = axes.bar([x - width / 2 - 0.02 for x in xs], said, width, color=SEA, zorder=3)
        bars_did = axes.bar([x + width / 2 + 0.02 for x in xs], did, width, color=TERRACOTTA, zorder=3)
        if len(rows) <= 14:
            for bars in (bars_said, bars_did):
                axes.bar_label(bars, fmt="%d", padding=2, fontsize=11 if len(rows) <= 8 else SMALL, family=MONO, weight=500)
            axes.set_yticks([])
        else:
            top = max(said + did + [1])
            axes.set_yticks([0, top], ["0", str(top)], family=MONO, weight=500, fontsize=SMALL)
        axes.axhline(0, color=theme.LINE, linewidth=1)
        axes.set_ylim(0, max(said + did + [1]) * 1.2)
        _date_ticks(axes, [r["date"] for r in rows])
        axes.set_xlim(-0.6, len(rows) - 0.4)
        legend_below(figure, [(bars_said, f"read the day {side}"),
                              (bars_did, "sold" if side == "bearish" else "bought")], ncol=2)
    return finish(figure, "said_vs_did")


# --- net_flow ---


async def load_net_flow(state: "RunState", start: date, end: date, variant: str | None) -> Datum:
    flow = compute.net_flow_by_day(await days_of(state), start, end)
    _need(flow["days"])
    summary = {k: flow[k] for k in ("n_days", "n_days_net_out", "n_days_net_in", "total_net_flow_usd")}
    return Datum(f"{RECORD}: net flow by day", kzai_public_url("record"), {**flow, "summary": summary}, kind="crowd.net_flow")


def draw_net_flow(data: dict[str, Any], start: date, end: date, variant: str | None) -> ChartImage:
    rows = data["days"]
    _need(rows)
    values = [(r["net_flow_usd"] or 0) / 1000 for r in rows]
    few = len(rows) <= 14
    figure, axes = new_figure(1.6 if few else 2.0)
    with plt.rc_context(theme.RC):
        xs = list(range(len(rows)))
        bars = axes.bar(xs, values, 0.42 if few else 0.62, color=[SEA if v >= 0 else TERRACOTTA for v in values], zorder=3)
        axes.axhline(0, color=INK, linewidth=0.8, zorder=4)
        lo, hi = min(values + [0]), max(values + [0])
        span = max(hi - lo, 1.0)
        if few:
            axes.bar_label(bars, labels=[fmt.thousands(r["net_flow_usd"] or 0) for r in rows], padding=2,
                           fontsize=11 if len(rows) <= 8 else SMALL, family=MONO, weight=500)
            axes.set_ylim(lo - span * 0.28, hi + span * 0.28)
            axes.set_yticks([])
            axes.set_xticks(xs, [fmt.day_month(r["date"]) for r in rows])
            axes.tick_params(axis="x", pad=2)
            axes.xaxis.set_ticks_position("top")
        else:
            axes.set_ylim(lo - span * 0.12, hi + span * 0.12)
            ticks = sorted({lo, 0.0, hi})
            ticks = [t for t in ticks if t == 0 or abs(t) > span * 0.12]
            axes.set_yticks(ticks, [("+" if t > 0 else "") + fmt.number(t) + ("K" if t else "") for t in ticks],
                            family=MONO, weight=500, fontsize=SMALL)
            _date_ticks(axes, [r["date"] for r in rows])
        axes.set_xlim(-0.6, len(rows) - 0.4)
    return finish(figure, "net_flow")


# --- flow_by_temperament ---


async def load_flow_by_temperament(state: "RunState", start: date, end: date, variant: str | None) -> Datum:
    flow = compute.flow_by_temperament(await days_of(state), start, end)
    _need(flow["n_days"] and flow["temperaments"])
    summary = {"n_days": flow["n_days"], "net_usd_by_temperament": {r["temperament"]: r["net_usd"] for r in flow["temperaments"]}}
    return Datum(f"{RECORD}: flows by temperament", kzai_public_url("record"), {**flow, "summary": summary},
                 kind="crowd.flow_by_temperament")


def draw_flow_by_temperament(data: dict[str, Any], start: date, end: date, variant: str | None) -> ChartImage:
    rows = data["temperaments"]
    _need(rows, "temperament")
    figure, axes = new_figure(1.95)
    with plt.rc_context(theme.RC):
        ys = list(range(len(rows)))[::-1]
        buys = [r["buy_usd"] / 1000 for r in rows]
        sells = [-r["sell_usd"] / 1000 for r in rows]
        bought = axes.barh(ys, buys, 0.58, color=SEA, zorder=3)
        sold = axes.barh(ys, sells, 0.58, color=TERRACOTTA, zorder=3)
        axes.bar_label(bought, labels=[f"+{fmt.number(v)}" if v >= 0.5 else "" for v in buys], padding=3,
                       fontsize=SMALL, family=MONO, weight=500)
        axes.bar_label(sold, labels=[fmt.number(v) if v <= -0.5 else "" for v in sells], padding=3,
                       fontsize=SMALL, family=MONO, weight=500)
        axes.axvline(0, color=INK, linewidth=0.8, zorder=4)
        reach = max(max(buys + [0]), -min(sells + [0]), 1.0)
        axes.set_xlim(-reach * 1.28, reach * 1.28)
        axes.set_xticks([])
        axes.set_yticks(ys, [f"{label(r['temperament'])} ({r['n_people']})" for r in rows])
        axes.tick_params(axis="y", labelcolor=INK, pad=4, labelsize=SMALL)
        legend_below(figure, [(sold, "sells, $K"), (bought, "buys, $K")], ncol=2)
    return finish(figure, "flow_by_temperament")


# --- sell_source ---


async def load_sell_source(state: "RunState", start: date, end: date, variant: str | None) -> Datum:
    data = compute.sell_source(await days_of(state), start, end)
    _need(data["days"])
    summary = {k: data[k] for k in ("sell_usd", "sell_usd_by_source", "sell_orders_by_source", "standing_order_share_pct",
                                    "stop_loss_share_pct")}
    return Datum(f"{RECORD}: selling by source", kzai_public_url("record"), {**data, "summary": summary}, kind="crowd.sell_source")


def draw_sell_source(data: dict[str, Any], start: date, end: date, variant: str | None) -> ChartImage:
    rows = data["days"]
    _need(rows)
    stops = [(r["usd"].get("stop_loss") or 0) / 1000 for r in rows]
    own = [(r["usd"].get("own_decision") or 0) / 1000 for r in rows]
    other = [sum(v for k, v in r["usd"].items() if k not in ("stop_loss", "own_decision")) / 1000 for r in rows]
    totals = [a + b + c for a, b, c in zip(stops, other, own)]
    figure, axes = new_figure(2.5)
    with plt.rc_context(theme.RC):
        xs = list(range(len(rows)))
        width = 0.5 if len(rows) <= 14 else 0.68
        b1 = axes.bar(xs, stops, width, color=TERRACOTTA, zorder=3)
        b2 = axes.bar(xs, other, width, bottom=stops, color=FAINT, zorder=3)
        b3 = axes.bar(xs, own, width, bottom=[a + b for a, b in zip(stops, other)], color=SEA, zorder=3)
        top = max(totals + [1.0])
        if len(rows) <= 14:
            for x, total, s, r in zip(xs, totals, stops, rows):
                if total >= 0.5:
                    axes.text(x, total + top * 0.03, fmt.number(total), ha="center", va="bottom", fontsize=11 if len(rows) <= 8 else SMALL,
                              family=MONO, weight=500)
                n_stops = (r.get("orders") or {}).get("stop_loss")
                if n_stops and s >= top * 0.12:
                    axes.text(x, s / 2, str(n_stops), ha="center", va="center", fontsize=SMALL, color=theme.PAPER, weight=600)
            axes.set_yticks([])
        else:
            axes.set_yticks([0, top], ["0", fmt.number(top) + "K"], family=MONO, weight=500, fontsize=SMALL)
        axes.axhline(0, color=theme.LINE, linewidth=1)
        axes.set_ylim(0, top * 1.22)
        _date_ticks(axes, [r["date"] for r in rows])
        axes.set_xlim(-0.6, len(rows) - 0.4)
        entries = [(b1, "sold by stop-loss orders, $K")]
        if any(other):
            entries.append((b2, "other standing orders, $K"))
        entries.append((b3, "sold by own decision, $K"))
        legend_below(figure, entries, ncol=len(entries) if len(entries) < 3 else 2)
    return finish(figure, "sell_source")


# --- scorecard ---


async def load_scorecard(state: "RunState", start: date, end: date, variant: str | None) -> Datum:
    view = await kzai_route("scorecard")
    data = compute.scorecard_calls(view.data, await days_of(state), start, end)
    _need(data["calls"], "call (bullish or bearish verdict)")
    summary = {k: data[k] for k in ("window", "n_calls", "n_right", "n_wrong", "hit_rate_pct", "bullish", "bearish", "wrong_days")}
    return Datum("KZAI scorecard, with forward moves computed by Kirke", view.url, {**data, "summary": summary},
                 kind="crowd.scorecard")


def draw_scorecard(data: dict[str, Any], start: date, end: date, variant: str | None) -> ChartImage:
    calls = [c for c in data["calls"] if c.get("next_day_pct") is not None]
    _need(calls, "judged call")
    xs = list(range(len(calls)))
    vals = [c["next_day_pct"] for c in calls]
    figure, axes = new_figure(2.6)
    with plt.rc_context(theme.RC):
        colors = [SEA if c["outcome"] == "right" else TERRACOTTA for c in calls]
        axes.bar(xs, vals, 0.56, color=colors, zorder=3)
        axes.axhline(0, color=INK, linewidth=0.8, zorder=4)
        lo, hi = min(vals + [0]), max(vals + [0])
        span = max(hi - lo, 0.5)
        size = 9.5 if len(calls) <= 18 else 8.0
        for x, v, c in zip(xs, vals, calls):
            axes.text(x, v + (span * 0.03 if v >= 0 else -span * 0.03), _pct(v), ha="center",
                      va="bottom" if v >= 0 else "top", fontsize=size, family=MONO, weight=500)
            axes.scatter([x], [lo - span * 0.2], marker="^" if c["verdict"] == "bullish" else "v", s=40, color=INK, zorder=4)
        axes.set_ylim(lo - span * 0.3, hi + span * 0.16)
        axes.set_yticks([])
        _date_ticks(axes, [c["date"] for c in calls], most=10)
        axes.tick_params(axis="x", labelsize=SMALL if len(calls) <= 12 else 9)
        axes.set_xlim(-0.7, len(calls) - 0.3)
        up = axes.scatter([], [], marker="^", s=40, color=INK)
        down = axes.scatter([], [], marker="v", s=40, color=INK)
        legend_below(figure, [(Patch(color=SEA), "next close moved with the verdict"),
                              (Patch(color=TERRACOTTA), "next close moved against it"),
                              (up, "bullish verdict"), (down, "bearish verdict")], ncol=2)
    return finish(figure, "scorecard")


# --- similar_days ---


async def load_similar_days(state: "RunState", start: date, end: date, variant: str | None) -> Datum:
    """The crowd desk's own similar_days result when it filed one for a day up to ``end``; otherwise
    the six days nearest the window's last stored day."""
    filed = [row for row in state.log.rows.values() if row.kind == "crowd.similar_days"
             and isinstance(row.data, dict) and str(row.data.get("focus_day", "")) <= str(end)]
    if filed:
        row = filed[-1]
        return Datum(row.source, row.url, {**row.data, "from_evidence": row.key,
                                           "summary": _similar_summary(row.data)}, kind="crowd.similar_days")
    days = await days_of(state)
    stored = [d["run"]["simulation_date"] for d in days if d["run"]["simulation_date"] <= str(end)]
    _need(stored)
    data = compute.similar_days(days, focus=stored[-1])
    return Datum(f"{RECORD}: days like the focus day and what followed", kzai_public_url("record"),
                 {**data, "summary": _similar_summary(data)}, kind="crowd.similar_days")


def _similar_summary(data: dict[str, Any]) -> dict[str, Any]:
    return {k: data.get(k) for k in ("focus_day", "method", "condition", "n", "n_with_next_day", "n_higher_next_day",
                                     "n_with_full_horizon", "n_price_higher_after", "n_price_lower_after")}


def draw_similar_days(data: dict[str, Any], start: date, end: date, variant: str | None) -> ChartImage:
    rows = data["days"]
    _need(rows, "similar day")
    xs = list(range(len(rows)))
    figure, axes = new_figure(2.4)
    with plt.rc_context(theme.RC):
        w = 0.34
        one = [r.get("next_day_pct") if r.get("next_day_pct") is not None else 0 for r in rows]
        seven = [r.get("next_7d_pct") if r.get("next_7d_pct") is not None else 0 for r in rows]
        b1 = axes.bar([x - w / 2 - 0.02 for x in xs], one, w, color=SEA, zorder=3)
        b7 = axes.bar([x + w / 2 + 0.02 for x in xs], seven, w, color=FAINT, zorder=3)
        axes.axhline(0, color=INK, linewidth=0.8, zorder=4)
        lo, hi = min(one + seven + [0]), max(one + seven + [0])
        span = max(hi - lo, 0.5)
        size = 8.8 if len(rows) <= 8 else 7.5
        for x, r in zip(xs, rows):
            for off, key in ((-w / 2 - 0.02, "next_day_pct"), (w / 2 + 0.02, "next_7d_pct")):
                v = r.get(key)
                if v is None:
                    axes.text(x + off, span * 0.03, "–", ha="center", va="bottom", fontsize=9.5, color=FAINT)
                else:
                    axes.text(x + off, v + (span * 0.025 if v >= 0 else -span * 0.025), _pct(v), ha="center",
                              va="bottom" if v >= 0 else "top", fontsize=size, family=MONO, weight=500)
        axes.set_ylim(lo - span * 0.18, hi + span * 0.2)
        axes.set_yticks([])
        _date_ticks(axes, [r["date"] for r in rows], most=10)
        axes.set_xlim(-0.6, len(rows) - 0.4)
        legend_below(figure, [(b1, "price the next day"), (b7, "7 days later (– : not complete yet)")], ncol=2)
    return finish(figure, "similar_days")


# --- crowd_vs_market ---


ETF_DEFAULT_DAYS = 90      # etf_flows' own default: a chart inside it shares the run's one fetch (15 calls a day per IP)


async def _etf_series(state: "RunState", start: date) -> tuple[str, str | None, list[dict[str, Any]]]:
    """The spot-ETF daily net flow (USD millions): the flows desk's own evidence row when it filed one
    covering the window, else ``app.sources.flows.etf_flows`` with its default span when the window fits."""
    for row in reversed(list(state.log.rows.values())):
        series = row.data.get("series") if row.kind == "flows.etf_flows" and isinstance(row.data, dict) else None
        if series and str(series[0].get("date")) <= str(start):
            return row.source, row.url, series
    from app.sources.flows import etf_flows      # the flows desk's source, imported here so this module loads without it

    span = (state.today - start).days + 7
    datum = await (etf_flows() if span <= ETF_DEFAULT_DAYS else etf_flows(days=span))
    return datum.source, datum.url, datum.data["series"]


async def load_crowd_vs_market(state: "RunState", start: date, end: date, variant: str | None) -> Datum:
    from app.sources.prices import daily_closes, standard_candles

    days = await days_of(state)
    if variant == "etf":
        source, url, series = await _etf_series(state, start)
        data = compute.crowd_vs_market(days, start, end, [r for r in series if str(start) <= str(r["date"]) <= str(end)],
                                       "etf_net_flow_usd_million")
        name = f"{RECORD} beside {source}"
    else:
        candles = await standard_candles("BTC", "1d")
        series = [{"date": d, "value": v} for d, v in daily_closes(candles) if str(start - timedelta(days=1)) <= d <= str(end)]
        data = compute.crowd_vs_market(days, start, end, series, "btc_close_usd", change=True)
        name, url = f"{RECORD} beside {candles.source} daily closes", kzai_public_url("record")
    _need(data["days"])
    data["variant"] = variant or "price"
    data["summary"] = {k: data[k] for k in ("market", "n_days", "n_days_both_known", "n_days_same_direction", "n_days_opposite")}
    return Datum(name, url, data, kind="crowd.crowd_vs_market")


def draw_crowd_vs_market(data: dict[str, Any], start: date, end: date, variant: str | None) -> ChartImage:
    rows = data["days"]
    _need(rows)
    market = data["market"]
    crowd = [(r["crowd_net_flow_usd"] or 0) / 1000 for r in rows]
    xs = list(range(len(rows)))
    etf = (variant or data.get("variant")) == "etf"
    figure, axes = new_figure(2.5)
    with plt.rc_context(theme.RC):
        width = 0.36 if etf else 0.55
        reach = max(abs(v) for v in crowd + [1.0]) * 1.18
        left = axes.bar([x - (width / 2 + 0.02 if etf else 0) for x in xs], crowd, width, color=SEA, zorder=3)
        axes.axhline(0, color=INK, linewidth=0.8, zorder=4)
        axes.set_ylim(-reach, reach)
        axes.set_yticks([-reach / 1.18, 0, reach / 1.18], [fmt.number(-reach / 1.18) + "K", "0", "+" + fmt.number(reach / 1.18) + "K"],
                        family=MONO, weight=500, fontsize=SMALL, color=SEA)
        right = axes.twinx()
        for side in ("top", "right", "left", "bottom"):
            right.spines[side].set_visible(False)
        right.tick_params(axis="y", length=0, labelsize=SMALL)
        if etf:
            values = [r.get(market) for r in rows]
            known = [(x, v) for x, v in zip(xs, values) if v is not None]
            r_reach = max([abs(v) for _, v in known] + [1.0]) * 1.18
            other = right.bar([x + width / 2 + 0.02 for x, _ in known], [v for _, v in known], width, color=TERRACOTTA, zorder=3)
            right.set_ylim(-r_reach, r_reach)
            right.set_yticks([-r_reach / 1.18, r_reach / 1.18], [fmt.number(-r_reach / 1.18) + "M", "+" + fmt.number(r_reach / 1.18) + "M"],
                             family=MONO, weight=500, color=TERRACOTTA)
            entries = [(left, "KZAI crowd's net flow, $K (left)"), (other, "US spot ETFs' net flow, $M (right)")]
        else:
            values = [r.get(market) for r in rows]
            known = [(x, v) for x, v in zip(xs, values) if v is not None]
            line, = right.plot([x for x, _ in known], [v for _, v in known], color=INK, linewidth=1.9, zorder=5,
                               solid_capstyle="round")
            lo, hi = min(v for _, v in known), max(v for _, v in known)
            pad = (hi - lo) * 0.25 or 1.0
            right.set_ylim(lo - pad, hi + pad)
            right.set_yticks([lo, hi], [fmt.compact_price(lo), fmt.compact_price(hi)], family=MONO, weight=500, color=INK)
            entries = [(left, "KZAI crowd's net flow, $K (left)"), (line, "BTC close (right)")]
        _date_ticks(axes, [r["date"] for r in rows])
        axes.set_xlim(-0.7, len(rows) - 0.3)
        legend_below(figure, entries, ncol=2)
    return finish(figure, "crowd_vs_market")


# --- altcoin_crowds ---


async def load_altcoin_crowds(state: "RunState", start: date, end: date, variant: str | None) -> Datum:
    alts = await asyncio.gather(*[coin_days(COINS[c][0], start, end) for c in ALTCOINS])
    data = side_by_side({"bitcoin": await days_of(state), **dict(zip(ALTCOINS, alts))}, start, end)
    if not any(c.get("n_days") for c in data["coins"] if c["coin"] != "bitcoin"):
        raise ValueError("no altcoin day stored in this window")
    return Datum(f"{RECORD}: the three crowds' verdicts side by side", kzai_public_url("record"), data, kind="crowd.altcoins")


def draw_altcoin_crowds(data: dict[str, Any], start: date, end: date, variant: str | None) -> ChartImage:
    days = data["by_day"]
    _need(days)
    coins = [c for c in data["coins"] if c.get("n_days")]
    colour = {"bullish": SEA, "bearish": TERRACOTTA, "neutral": theme.TRACK}
    split_days = {s["date"] for s in data.get("splits") or []}
    figure, axes = new_figure(0.75 + 0.62 * len(coins))
    with plt.rc_context(theme.RC):
        for y, coin in enumerate(coins):
            row = len(coins) - 1 - y
            for x, day in enumerate(days):
                cell = day.get(coin["coin"])
                if not cell:
                    continue
                axes.add_patch(plt.Rectangle((x - 0.42, row - 0.34), 0.84, 0.68, color=colour.get(cell["verdict"], theme.TRACK),
                                             linewidth=0, zorder=2))
                move = cell.get("day_move_pct")
                if move is not None:
                    ink = theme.PAPER if cell["verdict"] in ("bullish", "bearish") else INK
                    axes.text(x, row, _pct(move), ha="center", va="center", fontsize=SMALL - 1.5, family=MONO, color=ink, zorder=3)
        for x, day in enumerate(days):
            if day["date"] in split_days:
                axes.add_patch(plt.Rectangle((x - 0.48, -0.44), 0.96, len(coins) - 0.12, fill=False, edgecolor=INK,
                                             linewidth=1.1, linestyle=(0, (2, 2)), zorder=4))
        axes.set_xlim(-0.6, len(days) - 0.4)
        axes.set_ylim(-0.55, len(coins) - 0.45)
        axes.set_yticks(range(len(coins)), [c["name"] for c in reversed(coins)], family=MONO, weight=500)
        _date_ticks(axes, [d["date"] for d in days], most=10)
        for side in ("left", "bottom"):
            axes.spines[side].set_visible(False)
        axes.tick_params(length=0)
        axes.grid(False)
        entries = [(Patch(color=SEA), "bullish verdict"), (Patch(color=TERRACOTTA), "bearish verdict"),
                   (Patch(color=theme.TRACK), "neutral"),
                   (Patch(fill=False, edgecolor=INK, linestyle=(0, (2, 2))), "crowds split")]
        legend_below(figure, entries, ncol=4)
    return finish(figure, "altcoin_crowds")


CHARTS: dict[str, ChartSpec] = {
    "price_verdicts": ChartSpec("price_verdicts", load_price_verdicts, draw_price_verdicts, default_days=60),
    "said_vs_did": ChartSpec("said_vs_did", load_said_vs_did, draw_said_vs_did, variants=("bearish", "bullish"), default_days=6),
    "net_flow": ChartSpec("net_flow", load_net_flow, draw_net_flow, default_days=6),
    "flow_by_temperament": ChartSpec("flow_by_temperament", load_flow_by_temperament, draw_flow_by_temperament, default_days=6),
    "sell_source": ChartSpec("sell_source", load_sell_source, draw_sell_source, default_days=6),
    "scorecard": ChartSpec("scorecard", load_scorecard, draw_scorecard, default_days=60),
    "similar_days": ChartSpec("similar_days", load_similar_days, draw_similar_days, default_days=60),
    "crowd_vs_market": ChartSpec("crowd_vs_market", load_crowd_vs_market, draw_crowd_vs_market, variants=("price", "etf"),
                                 default_days=13),
    "altcoin_crowds": ChartSpec("altcoin_crowds", load_altcoin_crowds, draw_altcoin_crowds, default_days=6),
}
