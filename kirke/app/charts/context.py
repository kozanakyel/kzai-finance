"""The context charts: the macro backdrop and the mood outside the simulation.

    btc_vs_assets    Bitcoin, the S&P 500, gold and the dollar index, each 100 on the window's first close
    rates_dollar     the US 10-year yield (FRED) and the dollar index (Yahoo DXY)
    fear_greed       the Crypto Fear and Greed index beside the BTC close
    search_interest  Google search interest, week by week

Loaders call the same sources the macro and news desks call (made once per run); ``search_interest``
draws the news desk's own evidence when it filed one, and otherwise spends one paid search.
Drawers draw from that data alone, in the brand theme, with no title.
"""
from __future__ import annotations

from datetime import date, timedelta
from typing import TYPE_CHECKING, Any, Callable

from matplotlib import pyplot as plt

from app.charts import theme
from app.charts.spec import ChartSpec
from app.charts.theme import FAINT, INK, MONO, SEA, SMALL, TERRACOTTA, ChartImage, finish, legend_below, new_figure
from app.evidence.log import Datum
from app.shared import fmt
from app.shared.errors import BudgetExceeded

if TYPE_CHECKING:
    from app.runtime.state import RunState

Points = list[dict[str, Any]]


def _in(points: Points, start: date | str, end: date | str) -> Points:
    return [p for p in points if str(start) <= str(p["date"]) <= str(end)]


def _xy(points: Points) -> tuple[list[date], list[float]]:
    return [date.fromisoformat(str(p["date"])[:10]) for p in points], [p["value"] for p in points]


def _date_axis(axes: plt.Axes, a: date, b: date, room: float = 0.12) -> None:
    """Dates under a line chart: three days for a short window, month starts for a long one; room on the
    right for the end labels."""
    span = max((b - a).days, 1)
    axes.set_xlim(a - timedelta(days=span * 0.01), b + timedelta(days=max(1.0, span * room)))
    if span < 75:
        ticks = [a, a + (b - a) // 2, b]
        axes.set_xticks(ticks, [fmt.day_month(t) for t in ticks], fontsize=SMALL)
        return
    step = max(1, round(span / 30 / 5))
    ticks, cur = [], date(a.year, a.month, 1)
    while cur <= b:
        if cur >= a:
            ticks.append(cur)
        m = cur.month - 1 + step
        cur = date(cur.year + m // 12, m % 12 + 1, 1)
    axes.set_xticks(ticks, [f"{fmt.MONTHS[t.month - 1]} '{str(t.year)[2:]}" for t in ticks], fontsize=SMALL)


def _end_labels(axes: plt.Axes, ends: list[tuple[float, date, str, str]], lo: float, hi: float, height: float) -> None:
    """Each line's last value at its end, in its colour, kept a line apart."""
    gap = 11.0 * (hi - lo) / (height * 72 * 0.62) if hi > lo else 0.0
    last = None
    for value, x, color, text in sorted(ends):
        at = value if last is None else max(value, last + gap)
        axes.annotate(text, (x, at), xytext=(6, 0), textcoords="offset points", ha="left", va="center",
                      fontsize=SMALL, family=MONO, weight=500, color=color)
        last = at


def _limits(values: list[float], pad: float = 0.12) -> tuple[float, float]:
    lo, hi = min(values), max(values)
    span = (hi - lo) or abs(hi) * 0.05 or 1.0
    return lo - span * pad, hi + span * pad


def _twin_lines(left: tuple[str, Points, str, Callable[[float], str]], right: tuple[str, Points, str, Callable[[float], str]],
                kind: str, height: float = 2.3, left_refs: tuple[float, ...] = ()) -> ChartImage:
    """Two series with their own scales: the left one on the main axes, the right one on a twin."""
    figure, axes = new_figure(height)
    with plt.rc_context(theme.RC):
        (lname, lpoints, lcolor, lfmt), (rname, rpoints, rcolor, rfmt) = left, right
        lx, ly = _xy(lpoints)
        rx, ry = _xy(rpoints)
        line_l, = axes.plot(lx, ly, color=lcolor, linewidth=2.0, solid_capstyle="round", zorder=3)
        lo, hi = _limits(ly + list(left_refs))
        axes.set_ylim(lo, hi)
        for ref in left_refs:
            axes.axhline(ref, color=theme.TRACK, linewidth=0.8, zorder=1)
        ticks = list(left_refs)
        for v in (min(ly), max(ly)):
            if all(abs(v - t) > (hi - lo) * 0.09 for t in ticks):
                ticks.append(v)
        ticks.sort()
        axes.set_yticks(ticks, [lfmt(v) for v in ticks], family=MONO, weight=500, fontsize=SMALL, color=lcolor)
        twin = axes.twinx()
        for side in ("top", "right", "left", "bottom"):
            twin.spines[side].set_visible(False)
        twin.tick_params(axis="y", length=0, labelsize=SMALL)
        line_r, = twin.plot(rx, ry, color=rcolor, linewidth=1.7, solid_capstyle="round", zorder=4)
        rlo, rhi = _limits(ry)
        twin.set_ylim(rlo, rhi)
        twin.set_yticks([min(ry), max(ry)], [rfmt(min(ry)), rfmt(max(ry))], family=MONO, weight=500, color=rcolor)
        for x, y, color, f, ax in ((lx, ly, lcolor, lfmt, axes), (rx, ry, rcolor, rfmt, twin)):
            ax.scatter([x[-1]], [y[-1]], s=28, color=color, edgecolors=theme.PAPER, linewidths=1.2, zorder=5)
        a, b = min(lx[0], rx[0]), max(lx[-1], rx[-1])
        _date_axis(axes, a, b, room=0.03)
        legend_below(figure, [(line_l, f"{lname}: {lfmt(ly[-1])} (left)"), (line_r, f"{rname}: {rfmt(ry[-1])} (right)")], ncol=2)
    return finish(figure, kind)


# --- btc_vs_assets ---

DRAWN = (("Bitcoin", INK), ("S&P 500", SEA), ("gold", TERRACOTTA), ("US dollar index", FAINT))


async def load_btc_vs_assets(state: "RunState", start: date, end: date, variant: str | None) -> Datum:
    from app.sources.macro import btc_vs_assets

    datum = await btc_vs_assets(start.isoformat(), end.isoformat())
    return Datum(datum.source, datum.url, datum.data, kind="macro.btc_vs_assets")


def draw_btc_vs_assets(data: dict[str, Any], start: date, end: date, variant: str | None) -> ChartImage:
    assets = {a["name"]: a for a in data["assets"]}
    shown = [(name, color) for name, color in DRAWN if name in assets and len(assets[name]["series"]) > 1]
    if not shown:
        raise ValueError("no asset has two closes in this window")
    height = 2.5
    figure, axes = new_figure(height)
    with plt.rc_context(theme.RC):
        handles, ends, values, xs = [], [], [100.0], []
        for name, color in shown:
            x, y = _xy(assets[name]["series"])
            line, = axes.plot(x, y, color=color, linewidth=2.1 if name == "Bitcoin" else 1.6, solid_capstyle="round",
                              zorder=4 if name == "Bitcoin" else 3)
            axes.scatter([x[-1]], [y[-1]], s=26, color=color, edgecolors=theme.PAPER, linewidths=1.2, zorder=5)
            ends.append((y[-1], x[-1], color, fmt.pct(y[-1] - 100, 0)))
            handles.append((line, name))
            values += y
            xs += [x[0], x[-1]]
        lo, hi = _limits(values)
        axes.set_ylim(lo, hi)
        axes.axhline(100, color=theme.TRACK, linewidth=0.9, zorder=1)
        axes.set_yticks([100], ["100"], family=MONO, weight=500, fontsize=SMALL)
        _end_labels(axes, ends, lo, hi, height)
        _date_axis(axes, min(xs), max(xs))
        legend_below(figure, handles, ncol=len(handles))
    return finish(figure, "btc_vs_assets")


# --- rates_dollar ---


async def load_rates_dollar(state: "RunState", start: date, end: date, variant: str | None) -> Datum:
    from app.sources.macro import fred_series, yahoo_history

    yields, dollar = await fred_series("DGS10"), await yahoo_history("DX-Y.NYB")
    y10, dxy = _in(yields.data["series"], start, end), _in(dollar.data["series"], start, end)
    if len(y10) < 2 or len(dxy) < 2:
        raise ValueError("too few values of the 10-year yield or the dollar index in this window")
    summary = {"ten_year_yield_pct": {"from": y10[0], "to": y10[-1], "change_bp": round((y10[-1]["value"] - y10[0]["value"]) * 100, 1)},
               "dollar_index": {"from": dxy[0], "to": dxy[-1],
                                "change_pct": round((dxy[-1]["value"] / dxy[0]["value"] - 1) * 100, 2)}}
    return Datum("FRED (DGS10) and Yahoo Finance (DX-Y.NYB)", "https://fred.stlouisfed.org/series/DGS10",
                 {"ten_year_yield": y10, "dollar_index": dxy, "summary": summary}, kind="macro.rates_dollar")


def draw_rates_dollar(data: dict[str, Any], start: date, end: date, variant: str | None) -> ChartImage:
    return _twin_lines(("US 10-year yield", data["ten_year_yield"], SEA, lambda v: f"{v:.2f}%"),
                       ("dollar index (DXY)", data["dollar_index"], TERRACOTTA, lambda v: f"{v:.1f}"), "rates_dollar")


# --- fear_greed ---


async def load_fear_greed(state: "RunState", start: date, end: date, variant: str | None) -> Datum:
    from app.sources.prices import daily_closes, standard_candles
    from app.sources.sentiment import fear_greed

    index, candles = await fear_greed(), await standard_candles("BTC", "1d")
    points = _in(index.data["series"], start, end)
    closes = [{"date": d, "value": v} for d, v in daily_closes(candles) if str(start) <= d <= str(end)]
    if len(points) < 2:
        raise ValueError("too few Fear and Greed values in this window")
    values = [p["value"] for p in points]
    summary = {"from": points[0], "to": points[-1], "low": min(values), "high": max(values),
               "days_at_or_below_25": sum(1 for v in values if v <= 25), "n_days": len(points),
               "latest_label": index.data.get("latest_label")}
    return Datum(f"{index.source} and {candles.source} daily closes", index.url,
                 {"index": points, "btc_close": closes, "summary": summary}, kind="sentiment.fear_greed")


def draw_fear_greed(data: dict[str, Any], start: date, end: date, variant: str | None) -> ChartImage:
    if not data["btc_close"]:
        raise ValueError("no BTC close in this window")
    return _twin_lines(("Fear and Greed", data["index"], TERRACOTTA, lambda v: f"{v:.0f}"),
                       ("BTC close", data["btc_close"], INK, fmt.compact_price), "fear_greed", left_refs=(25.0, 75.0))


# --- search_interest ---


async def load_search_interest(state: "RunState", start: date, end: date, variant: str | None) -> Datum:
    """The news desk's own Google Trends evidence when it filed one; otherwise one paid call for "bitcoin",
    taken from the run's search budget."""
    rows = [r for r in state.log.rows.values() if r.kind == "social.search_interest" and isinstance(r.data, dict)]
    if rows:
        row = rows[-1]
        datum = Datum(row.source, row.url, {**row.data, "from_evidence": row.key})
    else:
        if not await state.take_searches(1):
            raise BudgetExceeded("the run's paid-search budget is used up")
        from app.sources.social import search_interest

        datum = await search_interest("bitcoin")
    data = dict(datum.data)
    data["by_keyword"] = {k: _in(v, start - timedelta(days=7), end) for k, v in data["by_keyword"].items()}
    if not any(len(v) > 1 for v in data["by_keyword"].values()):
        raise ValueError("too few weeks of search interest in this window")
    return Datum(datum.source, datum.url, data, kind="social.search_interest")


def draw_search_interest(data: dict[str, Any], start: date, end: date, variant: str | None) -> ChartImage:
    height = 2.2
    colors = (SEA, TERRACOTTA, FAINT, INK)
    figure, axes = new_figure(height)
    with plt.rc_context(theme.RC):
        handles, ends, values, xs = [], [], [], []
        for (name, points), color in zip(data["by_keyword"].items(), colors):
            if len(points) < 2:
                continue
            x, y = _xy(points)
            line, = axes.plot(x, y, color=color, linewidth=2.0 if color == SEA else 1.6, solid_capstyle="round", zorder=3)
            axes.scatter([x[-1]], [y[-1]], s=26, color=color, edgecolors=theme.PAPER, linewidths=1.2, zorder=5)
            ends.append((y[-1], x[-1], color, f"{y[-1]:.0f}"))
            handles.append((line, f'"{name}"'))
            values += y
            xs += [x[0], x[-1]]
        lo, hi = 0.0, max(values + [10.0]) * 1.12
        axes.set_ylim(lo, hi)
        top = max(values)
        axes.axhline(top, color=theme.TRACK, linewidth=0.8, zorder=1)
        axes.set_yticks([0, top], ["0", f"{top:.0f}"], family=MONO, weight=500, fontsize=SMALL)
        _end_labels(axes, ends, lo, hi, height)
        _date_axis(axes, min(xs), max(xs))
        legend_below(figure, handles, ncol=len(handles))
    return finish(figure, "search_interest")


CHARTS: dict[str, ChartSpec] = {
    "btc_vs_assets": ChartSpec("btc_vs_assets", load_btc_vs_assets, draw_btc_vs_assets, default_days=30),
    "rates_dollar": ChartSpec("rates_dollar", load_rates_dollar, draw_rates_dollar, default_days=180),
    "fear_greed": ChartSpec("fear_greed", load_fear_greed, draw_fear_greed, default_days=90),
    "search_interest": ChartSpec("search_interest", load_search_interest, draw_search_interest, default_days=365),
}
