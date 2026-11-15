"""The chart catalogue. A report may only use these; a model never draws freely.

    price_verdicts       the close with the crowd's daily verdict markers, replay and live split
    said_vs_did          per day: how many read the day one way, how many traded that way
    net_flow             per day: dollars bought minus dollars sold
    flow_by_temperament  the six temperaments: who bought, who sold

Each takes KZAI days (``kzai_days`` payloads, oldest first), draws with the brand theme and
returns the image together with the rows it drew, so the chart has its own evidence.
"""
from __future__ import annotations

from datetime import date
from typing import Any

from matplotlib import pyplot as plt

from desk.charts import theme
from desk.charts.theme import ChartImage, FAINT, INK, LINE, MONO, SEA, TERRACOTTA, finish, new_figure
from desk.crowd import compute
from desk.kzai.days import calendar
from desk.kzai.temperaments import label
from desk.report import i18n

KINDS = ("price_verdicts", "said_vs_did", "net_flow", "flow_by_temperament")


def _legend(axes, handles_labels: list[tuple[Any, str]], ncol: int) -> None:
    handles, labels = zip(*handles_labels)
    axes.legend(handles, labels, loc="upper left", bbox_to_anchor=(0, -0.13), ncol=ncol, handlelength=1.0,
                handletextpad=0.5, columnspacing=1.6, borderaxespad=0)


def price_verdicts(days: list[dict[str, Any]], lang: str) -> tuple[ChartImage, dict[str, Any]]:
    rows = calendar(days)
    xs = list(range(len(rows)))
    closes = [r["close"] for r in rows]
    figure, axes = new_figure(2.75)
    with plt.rc_context(theme.RC):
        low, high = min(closes), max(closes)
        pad = (high - low) * 0.16 or 1.0
        for level in (high, low):
            axes.axhline(level, color=theme.TRACK, linewidth=0.8, zorder=1)
        axes.plot(xs, closes, color=INK, linewidth=1.5, solid_capstyle="round", solid_joinstyle="round", zorder=3)
        offset = (high - low) * 0.07
        bullish = [(x, c + offset) for x, c, r in zip(xs, closes, rows) if r["verdict"] == "bullish"]
        bearish = [(x, c - offset) for x, c, r in zip(xs, closes, rows) if r["verdict"] == "bearish"]
        up = axes.scatter(*zip(*bullish), marker="^", s=34, color=SEA, edgecolors=theme.PAPER, linewidths=0.6, zorder=4) \
            if bullish else axes.scatter([], [], marker="^", s=34, color=SEA)
        down = axes.scatter(*zip(*bearish), marker="v", s=34, color=TERRACOTTA, edgecolors=theme.PAPER, linewidths=0.6,
                            zorder=4) if bearish else axes.scatter([], [], marker="v", s=34, color=TERRACOTTA)
        first_live = next((i for i, r in enumerate(rows) if r["mode"] == "live"), None)
        if first_live not in (None, 0):
            boundary = first_live - 0.5
            axes.axvline(boundary, color=FAINT, linewidth=0.8, linestyle=(0, (3, 3)), zorder=2)
            axes.text(boundary - 0.5, high + pad * 0.72, i18n.t(lang, "replay"), ha="right", va="center", color=FAINT, fontsize=7.5)
            axes.text(boundary + 0.5, high + pad * 0.72, i18n.t(lang, "live"), ha="left", va="center", color=FAINT, fontsize=7.5)
        axes.scatter([xs[-1]], [closes[-1]], s=30, color=INK, edgecolors=theme.PAPER, linewidths=1.2, zorder=5)
        axes.annotate(i18n.compact_price(closes[-1], lang), (xs[-1], closes[-1]), xytext=(-4, -13),
                      textcoords="offset points", ha="right", fontsize=7.5, family=MONO)
        axes.set_ylim(low - pad, high + pad)
        axes.set_xlim(-0.8, len(rows) - 0.2)
        axes.set_yticks([low, high], [i18n.compact_price(low, lang), i18n.compact_price(high, lang)], family=MONO)
        axes.set_xticks([xs[0], xs[-1]], [i18n.day_month(rows[0]["date"], lang), i18n.day_month(rows[-1]["date"], lang)])
        for tick, align in zip(axes.get_xticklabels(), ("left", "right")):
            tick.set_ha(align)
        blank = axes.scatter([], [], s=0)
        _legend(axes, [(up, i18n.t(lang, "bullish_verdict")), (down, i18n.t(lang, "bearish_verdict")),
                       (blank, i18n.t(lang, "neutral_unmarked"))], ncol=3)
    data = {"days": [{k: r[k] for k in ("date", "mode", "close", "verdict")} for r in rows],
            "first_live_day": rows[first_live]["date"] if first_live is not None else None,
            "n_bullish": len(bullish), "n_bearish": len(bearish), "n_neutral": len(rows) - len(bullish) - len(bearish)}
    return finish(figure, "price_verdicts"), data


def said_vs_did(days: list[dict[str, Any]], start: date, end: date, lang: str,
                side: str | None = None) -> tuple[ChartImage, dict[str, Any]]:
    rows = compute.said_vs_did(days, start, end)
    if side not in ("bearish", "bullish"):
        side = "bearish" if sum(r["read_bearish"] or 0 for r in rows) >= sum(r["read_bullish"] or 0 for r in rows) else "bullish"
    said_key, did_key = ("read_bearish", "sellers") if side == "bearish" else ("read_bullish", "buyers")
    said = [r[said_key] or 0 for r in rows]
    did = [r[did_key] or 0 for r in rows]
    figure, axes = new_figure(1.95)
    with plt.rc_context(theme.RC):
        width = 0.3
        xs = list(range(len(rows)))
        bars_said = axes.bar([x - width / 2 - 0.02 for x in xs], said, width, color=SEA, zorder=3)
        bars_did = axes.bar([x + width / 2 + 0.02 for x in xs], did, width, color=TERRACOTTA, zorder=3)
        for bars in (bars_said, bars_did):
            axes.bar_label(bars, fmt="%d", padding=2, fontsize=8, family=MONO)
        axes.axhline(0, color=theme.LINE, linewidth=1)
        axes.set_ylim(0, max(said + did + [1]) * 1.2)
        axes.set_yticks([])
        axes.set_xticks(xs, [i18n.day_month(r["date"], lang) for r in rows])
        axes.set_xlim(-0.6, len(rows) - 0.4)
        _legend(axes, [(bars_said, i18n.t(lang, f"read_{side}")), (bars_did, i18n.t(lang, "sold" if side == "bearish" else "bought"))], ncol=2)
    return finish(figure, "said_vs_did"), {"side": side, "start": str(start), "end": str(end), "days": rows}


def net_flow(days: list[dict[str, Any]], start: date, end: date, lang: str) -> tuple[ChartImage, dict[str, Any]]:
    flow = compute.net_flow_by_day(days, start, end)
    rows = flow["days"]
    values = [(r["net_flow_usd"] or 0) / 1000 for r in rows]
    figure, axes = new_figure(1.55)
    with plt.rc_context(theme.RC):
        xs = list(range(len(rows)))
        bars = axes.bar(xs, values, 0.42, color=[SEA if v >= 0 else TERRACOTTA for v in values], zorder=3)
        axes.bar_label(bars, labels=[i18n.thousands((r["net_flow_usd"] or 0), lang) for r in rows], padding=2,
                       fontsize=8, family=MONO)
        axes.axhline(0, color=INK, linewidth=0.8, zorder=4)
        span = max(max(values + [0]) - min(values + [0]), 1.0)
        axes.set_ylim(min(values + [0]) - span * 0.28, max(values + [0]) + span * 0.28)
        axes.set_yticks([])
        axes.set_xticks(xs, [i18n.day_month(r["date"], lang) for r in rows])
        axes.tick_params(axis="x", pad=2)
        axes.xaxis.set_ticks_position("top")
        axes.set_xlim(-0.6, len(rows) - 0.4)
    return finish(figure, "net_flow"), flow


def flow_by_temperament(days: list[dict[str, Any]], start: date, end: date, lang: str) -> tuple[ChartImage, dict[str, Any]]:
    flow = compute.flow_by_temperament(days, start, end)
    rows = flow["temperaments"]
    figure, axes = new_figure(1.95)
    with plt.rc_context(theme.RC):
        ys = list(range(len(rows)))[::-1]
        buys = [r["buy_usd"] / 1000 for r in rows]
        sells = [-r["sell_usd"] / 1000 for r in rows]
        bought = axes.barh(ys, buys, 0.52, color=SEA, zorder=3)
        sold = axes.barh(ys, sells, 0.52, color=TERRACOTTA, zorder=3)
        axes.bar_label(bought, labels=[f"+{i18n.number(v, lang)}" if v >= 0.5 else "" for v in buys], padding=3,
                       fontsize=7.5, family=MONO)
        axes.bar_label(sold, labels=[i18n.number(v, lang) if v <= -0.5 else "" for v in sells], padding=3,
                       fontsize=7.5, family=MONO)
        axes.axvline(0, color=INK, linewidth=0.8, zorder=4)
        reach = max(max(buys + [0]), -min(sells + [0]), 1.0)
        axes.set_xlim(-reach * 1.28, reach * 1.28)
        axes.set_xticks([])
        axes.set_yticks(ys, [f"{label(r['temperament'], lang)} ({r['n_people']})" for r in rows])
        axes.tick_params(axis="y", labelcolor=INK, pad=4)
        _legend(axes, [(sold, f"{i18n.t(lang, 'sells')}, {i18n.t(lang, 'thousand_usd')}"),
                       (bought, f"{i18n.t(lang, 'buys')}, {i18n.t(lang, 'thousand_usd')}")], ncol=2)
    return finish(figure, "flow_by_temperament"), flow


def render(kind: str, days: list[dict[str, Any]], *, start: date, end: date, lang: str,
           side: str | None = None) -> tuple[ChartImage, dict[str, Any]]:
    """Draw one catalogue chart. ``price_verdicts`` always covers the whole record."""
    if kind == "price_verdicts":
        return price_verdicts(days, lang)
    if kind == "said_vs_did":
        return said_vs_did(days, start, end, lang, side)
    if kind == "net_flow":
        return net_flow(days, start, end, lang)
    if kind == "flow_by_temperament":
        return flow_by_temperament(days, start, end, lang)
    raise ValueError(f"{kind!r} is not in the chart catalogue: {', '.join(KINDS)}")
