"""The market charts: Bitcoin on chain, Ethereum and stablecoins, capital flows and derivatives.

Each kind loads through the same source call its desk's tool makes (one fetch per run) and draws
from that data alone, in the brand theme: no title and no reading line in the image (the page sets
the writer's title above it and the reading line below), English labels, dates in UTC.

    price_vs_cost_basis  price, realized price, short-term holders' cost, 200-week average  (variant mvrv)
    exchange_flows       daily net flow of BTC onto exchanges                               (variant balance)
    stablecoin_supply    USDT and USDC on Ethereum                    (variants weekly_change, all_chains)
    eth_btc              the ETH/BTC ratio
    etf_flows            US spot ETF net flow per session, USD millions                     (variant cumulative)
    coinbase_premium     the Coinbase premium per day and its 30-day mean
    funding_oi           open interest over funding, two panels
    long_short           share of Binance accounts long, all and the largest
    liquidations         longs and shorts closed by force per day
"""
from __future__ import annotations

import asyncio
import inspect
import math
from datetime import date
from typing import TYPE_CHECKING, Any, Awaitable, Callable

from matplotlib import pyplot as plt
from matplotlib.patches import Patch

from app.charts import theme
from app.charts.spec import ChartSpec
from app.charts.theme import FAINT, INK, MONO, SEA, SMALL, TERRACOTTA, ChartImage, finish, legend_below, new_figure
from app.evidence.log import Datum
from app.sources import bitcoin_chain, derivatives, ethereum, flows

if TYPE_CHECKING:
    from app.runtime.state import RunState

MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
MINUS = "−"


# ── loading ──────────────────────────────────────────────────────────────────

async def _source(fn: Callable[..., Awaitable[Datum]], state: "RunState", start: date) -> Datum:
    """Call a source as the desk's tool does (with its defaults) when that reaches back to ``start``,
    so a run fetches it once; ask for more days only when the window needs them."""
    default = inspect.signature(fn).parameters["days"].default
    needed = (state.today - start).days + 2
    return await (fn() if needed <= default else fn(days=needed))


def _loader(fn: Callable[..., Awaitable[Datum]]) -> Callable[["RunState", date, date, "str | None"], Awaitable[Datum]]:
    async def load(state: "RunState", start: date, end: date, variant: str | None) -> Datum:
        return await _source(fn, state, start)
    return load


async def _load_stablecoins(state: "RunState", start: date, end: date, variant: str | None) -> Datum:
    fn = flows.stablecoin_supply if variant == "all_chains" else ethereum.stablecoins_on_ethereum
    return await _source(fn, state, start)


async def _load_funding_oi(state: "RunState", start: date, end: date, variant: str | None) -> Datum:
    funding, oi = await asyncio.gather(_source(derivatives.funding, state, start), derivatives.open_interest())
    return Datum(f"{funding.source}; {oi.source}", funding.url,
                 {"funding": funding.data["series"], "open_interest": oi.data["series"]}, kind="derivatives.funding_oi")


async def _load_long_short(state: "RunState", start: date, end: date, variant: str | None) -> Datum:
    return await derivatives.long_short()


# ── drawing helpers ──────────────────────────────────────────────────────────

def _rows(rows: list[dict[str, Any]], start: date, end: date) -> list[dict[str, Any]]:
    inside = [r for r in rows if str(start) <= r["date"] <= str(end)]
    if not inside:
        span = f"{rows[0]['date']} to {rows[-1]['date']}" if rows else "nothing"
        raise ValueError(f"no data between {start} and {end}: the series covers {span}")
    return inside


def _line(rows: list[dict[str, Any]], key: str) -> tuple[list[date], list[float]]:
    points = [(date.fromisoformat(r["date"]), r[key]) for r in rows if r.get(key) is not None]
    return [d for d, _ in points], [v for _, v in points]


def _dm(day: date | str) -> str:
    d = date.fromisoformat(day) if isinstance(day, str) else day
    return f"{d.day} {MONTHS[d.month - 1]}"


def _sign(value: float) -> str:
    return MINUS if value < 0 else ("+" if value > 0 else "")


def _date_axis(axes, a: date, b: date) -> None:
    """Three day labels for a short window, month labels for a long one; room on the right for end labels."""
    width = max((b - a).days, 1)
    axes.set_xlim(a.toordinal() - width * 0.02, b.toordinal() + width * 0.12)
    if width < 75:
        mid = date.fromordinal(a.toordinal() + width // 2)
        axes.set_xticks([t.toordinal() for t in (a, mid, b)], [_dm(t) for t in (a, mid, b)], fontsize=SMALL)
        return
    step = max(1, round(width / 30 / 5))
    ticks, year, month = [], a.year, a.month
    while date(year, month, 1) <= b:
        if date(year, month, 1) >= a:
            ticks.append(date(year, month, 1))
        month += step
        year, month = year + (month - 1) // 12, (month - 1) % 12 + 1
    axes.set_xticks([t.toordinal() for t in ticks], [f"{MONTHS[t.month - 1]} '{str(t.year)[2:]}" for t in ticks],
                    fontsize=SMALL)


def _y_ticks(axes, lo: float, hi: float, fmt: Callable[[float], str], zero: float | None = None) -> None:
    """Ticks at the low, the high and the reference line, never two on top of each other."""
    pad = (hi - lo) * 0.12 or abs(hi) * 0.05 or 1.0
    axes.set_ylim(lo - pad, hi + pad)
    ticks = [lo, hi] if zero is None else [v for v in sorted({lo, zero, hi}) if v == zero or abs(v - zero) > (hi - lo) * 0.14]
    if zero is None and hi - lo < 1e-12:
        ticks = [lo]
    labels = ["0" if v == 0 else fmt(v) for v in ticks]
    axes.set_yticks(ticks, labels, family=MONO, weight=500, fontsize=SMALL)
    for level in (lo, hi):
        axes.axhline(level, color=theme.TRACK, linewidth=0.8, zorder=1)


def _lines(kind: str, series: list[tuple[str, list[date], list[float], str, dict]], fmt: Callable[[float], str],
           height: float, zero: float | None = None, ncol: int = 2) -> ChartImage:
    """Lines over dates, each with its last value printed at its end; a legend when there are several."""
    series = [s for s in series if len(s[1]) >= 2]
    if not series:
        raise ValueError(f"{kind}: nothing to draw in this window")
    figure, axes = new_figure(height)
    with plt.rc_context(theme.RC):
        handles, ends = [], []
        lo = min(min(ys) for _, _, ys, _, _ in series)
        hi = max(max(ys) for _, _, ys, _, _ in series)
        if zero is not None:
            axes.axhline(zero, color=INK, linewidth=0.8, zorder=2)
            lo, hi = min(lo, zero), max(hi, zero)
        for label, xs, ys, color, style in series:
            x = [d.toordinal() for d in xs]
            line, = axes.plot(x, ys, color=color, linewidth=style.get("linewidth", 1.9),
                              linestyle=style.get("linestyle", "-"), solid_capstyle="round", zorder=3)
            axes.scatter([x[-1]], [ys[-1]], s=30, color=color, edgecolors=theme.PAPER, linewidths=1.2, zorder=5)
            handles.append((line, label))
            ends.append((ys[-1], x[-1], color))
        gap, last = 11.0 * (hi - lo) / (height * 72 * 0.62), None       # end labels at least a line apart
        for value, x, color in sorted(ends):
            at = value if last is None else max(value, last + gap)
            axes.annotate(fmt(value), (x, at), xytext=(6, 0), textcoords="offset points", ha="left", va="center",
                          fontsize=SMALL, family=MONO, weight=500, color=color)
            last = at
        _y_ticks(axes, lo, hi, fmt, zero)
        _date_axis(axes, min(s[1][0] for s in series), max(s[1][-1] for s in series))
        if len(series) > 1:
            legend_below(figure, handles, ncol=ncol)
    return finish(figure, kind)


def _day_ticks(axes, days: list[str], most: int = 6) -> None:
    """Day labels under bars: about ``most`` of them, always the last."""
    step = max(1, math.ceil(len(days) / most))
    where = list(range(len(days) - 1, -1, -step))[::-1]
    axes.set_xticks(where, [_dm(days[i]) for i in where], fontsize=SMALL)
    axes.set_xlim(-0.8, len(days) - 0.2)


def _bars(kind: str, days: list[str], values: list[float], colors: list[str], fmt: Callable[[float], str],
          height: float, legend: list[tuple[object, str]] | None = None, width: float = 0.72) -> ChartImage:
    """Bars per day around a zero line, ticked at the low, zero and the high."""
    if not values:
        raise ValueError(f"{kind}: nothing to draw in this window")
    figure, axes = new_figure(height)
    with plt.rc_context(theme.RC):
        xs = list(range(len(values)))
        axes.bar(xs, values, width, color=colors, zorder=3)
        axes.axhline(0, color=INK, linewidth=0.8, zorder=4)
        lo, hi = min(values + [0.0]), max(values + [0.0])
        _y_ticks(axes, lo, hi, fmt, zero=0.0)
        _day_ticks(axes, days)
        if legend:
            legend_below(figure, legend, ncol=len(legend))
    return finish(figure, kind)


def _usd_k(v: float) -> str:
    return f"{_sign(v) if v < 0 else ''}${abs(v) / 1000:,.1f}K"


def _usd_m(v: float) -> str:
    return f"{_sign(v)}${abs(v):,.0f}M"


def _usd_bn(v: float, signed: bool = False) -> str:
    return f"{_sign(v) if signed else (MINUS if v < 0 else '')}${abs(v):,.1f}bn"


def _sign_colors(values: list[float], up: str = SEA, down: str = TERRACOTTA) -> list[str]:
    return [up if v >= 0 else down for v in values]


# ── the charts ───────────────────────────────────────────────────────────────

def draw_price_vs_cost_basis(data: dict[str, Any], start: date, end: date, variant: str | None) -> ChartImage:
    rows = _rows(data["series"], start, end)
    if variant == "mvrv":
        return _lines("price_vs_cost_basis", [("MVRV", *_line(rows, "mvrv"), SEA, {})], lambda v: f"{v:.2f}", 2.1, zero=1.0)
    return _lines("price_vs_cost_basis", [
        ("BTC price", *_line(rows, "price_usd"), INK, {}),
        ("realized price: average cost of all coins", *_line(rows, "realized_price_usd"), SEA, {}),
        ("short-term holders' cost (about 7 days late)", *_line(rows, "sth_cost_usd"), TERRACOTTA, {}),
        ("200-week average", *_line(rows, "sma_200w_usd"), FAINT, {"linestyle": (0, (4, 3)), "linewidth": 1.4}),
    ], _usd_k, 2.8)


def draw_exchange_flows(data: dict[str, Any], start: date, end: date, variant: str | None) -> ChartImage:
    rows = _rows(data["series"], start, end)
    if variant == "balance":
        return _lines("exchange_flows", [("BTC on exchanges", *_line(rows, "balance_btc"), SEA, {})],
                      lambda v: f"{v / 1e6:.3f}M BTC", 2.1)
    rows = [r for r in rows if r.get("net_btc") is not None]
    values = [r["net_btc"] for r in rows]
    colors = _sign_colors(values, up=TERRACOTTA, down=SEA)
    legend = [(Patch(color=TERRACOTTA), "more BTC onto exchanges than off"),
              (Patch(color=SEA), "more BTC off exchanges than onto")]
    return _bars("exchange_flows", [r["date"] for r in rows], values, colors,
                 lambda v: f"{_sign(v)}{abs(v) / 1000:,.1f}K BTC", 2.3, legend)


def draw_stablecoin_supply(data: dict[str, Any], start: date, end: date, variant: str | None) -> ChartImage:
    rows = _rows(data["series"], start, end)
    if variant == "all_chains":
        label = "30-day change in dollar stablecoins on every chain"
        return _lines("stablecoin_supply", [(label, *_line(rows, "change_30d"), SEA, {})],
                      lambda v: _usd_bn(v, signed=True), 2.2, zero=0.0)
    if variant == "weekly_change":
        weekly = [r for r in rows[::-1][::7] if r.get("usdt_usdc_7d_change_bn") is not None][::-1]
        values = [r["usdt_usdc_7d_change_bn"] for r in weekly]
        return _bars("stablecoin_supply", [r["date"] for r in weekly], values, _sign_colors(values),
                     lambda v: _usd_bn(v, signed=True), 2.2, width=0.6)
    return _lines("stablecoin_supply", [("USDT on Ethereum", *_line(rows, "usdt_bn"), SEA, {}),
                                        ("USDC on Ethereum", *_line(rows, "usdc_bn"), TERRACOTTA, {})], _usd_bn, 2.4)


def draw_eth_btc(data: dict[str, Any], start: date, end: date, variant: str | None) -> ChartImage:
    rows = _rows(data["series"], start, end)
    return _lines("eth_btc", [("ETH/BTC", *_line(rows, "value"), SEA, {})], lambda v: f"{v:.4f}", 2.1)


def draw_etf_flows(data: dict[str, Any], start: date, end: date, variant: str | None) -> ChartImage:
    rows = _rows(data["series"], start, end)
    values = [r["value"] for r in rows]
    if variant == "cumulative":
        total, running = 0.0, []
        for v in values:
            total += v
            running.append(total)
        color = SEA if running[-1] >= 0 else TERRACOTTA
        return _lines("etf_flows", [("net flow summed from the first session", [date.fromisoformat(r["date"]) for r in rows],
                                     running, color, {})], _usd_m, 2.2, zero=0.0)
    legend = [(Patch(color=SEA), "money in"), (Patch(color=TERRACOTTA), "money out")]
    return _bars("etf_flows", [r["date"] for r in rows], values, _sign_colors(values), _usd_m, 2.3, legend)


def draw_coinbase_premium(data: dict[str, Any], start: date, end: date, variant: str | None) -> ChartImage:
    rows = _rows(data["series"], start, end)
    daily = [r for r in rows if r.get("value") is not None]
    if not daily:
        raise ValueError("coinbase_premium: nothing to draw in this window")
    fmt = lambda v: f"{_sign(v)}{abs(v):.3f}%"  # noqa: E731
    figure, axes = new_figure(2.2)
    with plt.rc_context(theme.RC):
        x = [date.fromisoformat(r["date"]).toordinal() for r in daily]
        values = [r["value"] for r in daily]
        axes.bar(x, values, 0.8, color=_sign_colors(values), alpha=0.45, zorder=3)
        mx, my = _line(rows, "mean_30d")
        handles = [(Patch(color=SEA, alpha=0.45), "daily premium")]
        lo, hi = min(values + [0.0]), max(values + [0.0])
        if len(mx) >= 2:
            line, = axes.plot([d.toordinal() for d in mx], my, color=INK, linewidth=1.9, zorder=5)
            axes.scatter([mx[-1].toordinal()], [my[-1]], s=30, color=INK, edgecolors=theme.PAPER, linewidths=1.2, zorder=6)
            axes.annotate(fmt(my[-1]), (mx[-1].toordinal(), my[-1]), xytext=(6, 0), textcoords="offset points", ha="left",
                          va="center", fontsize=SMALL, family=MONO, weight=500)
            handles.append((line, "30-day mean"))
        axes.axhline(0, color=INK, linewidth=0.8, zorder=4)
        _y_ticks(axes, lo, hi, fmt, zero=0.0)
        _date_axis(axes, date.fromordinal(x[0]), date.fromordinal(x[-1]))
        legend_below(figure, handles, ncol=2)
    return finish(figure, "coinbase_premium")


def draw_funding_oi(data: dict[str, Any], start: date, end: date, variant: str | None) -> ChartImage:
    funding = _rows(data["funding"], start, end)
    interest = _rows(data["open_interest"], start, end)
    # Binance's open interest keeps 30 days; a longer window draws Bybit's, which goes back 200.
    venue, key = ("Binance", "binance_btc")
    if sum(r.get(key) is not None for r in interest) < 0.8 * len(interest):
        venue, key = ("Bybit", "bybit_btc")
    ox, oy = _line(interest, key)
    fx, fy = _line(funding, "binance_pct")
    if len(ox) < 2 or not fx:
        raise ValueError("funding_oi: nothing to draw in this window")
    figure, first = new_figure(2.8)
    with plt.rc_context(theme.RC):
        first.remove()
        figure.get_layout_engine().set(hspace=0.12)
        grid = figure.add_gridspec(2, 1, height_ratios=[1.15, 1])
        top = figure.add_subplot(grid[0])
        bottom = figure.add_subplot(grid[1], sharex=top)
        oi_x = [d.toordinal() for d in ox]
        line, = top.plot(oi_x, oy, color=SEA, linewidth=1.9, solid_capstyle="round", zorder=3)
        top.scatter([oi_x[-1]], [oy[-1]], s=30, color=SEA, edgecolors=theme.PAPER, linewidths=1.2, zorder=5)
        oi_fmt = lambda v: f"{v / 1000:,.1f}K BTC"  # noqa: E731
        top.annotate(oi_fmt(oy[-1]), (oi_x[-1], oy[-1]), xytext=(6, 0), textcoords="offset points", ha="left", va="center",
                     fontsize=SMALL, family=MONO, weight=500, color=SEA)
        _y_ticks(top, min(oy), max(oy), oi_fmt)
        top.tick_params(axis="x", labelbottom=False)
        fund_fmt = lambda v: f"{_sign(v)}{abs(v):.4f}%"  # noqa: E731
        bottom.bar([d.toordinal() for d in fx], fy, 0.75, color=_sign_colors(fy), zorder=3)
        bottom.axhline(0, color=INK, linewidth=0.8, zorder=4)
        _y_ticks(bottom, min(fy + [0.0]), max(fy + [0.0]), fund_fmt, zero=0.0)
        a = min(ox[0], fx[0])
        b = max(ox[-1], fx[-1])
        _date_axis(bottom, a, b)
        legend_below(figure, [(line, f"open interest, {venue} BTCUSDT, BTC"),
                              (Patch(color=SEA), "funding, Binance, daily mean, % per 8 hours")], ncol=1)
    return finish(figure, "funding_oi")


def draw_long_short(data: dict[str, Any], start: date, end: date, variant: str | None) -> ChartImage:
    rows = _rows(data["series"], start, end)
    return _lines("long_short", [
        ("Binance accounts long, all accounts", *_line(rows, "accounts_long_pct"), SEA, {}),
        ("Binance's largest accounts, share of positions long", *_line(rows, "top_positions_long_pct"), TERRACOTTA, {}),
    ], lambda v: f"{v:.0f}%", 2.3, zero=50.0, ncol=1)


def draw_liquidations(data: dict[str, Any], start: date, end: date, variant: str | None) -> ChartImage:
    rows = [r for r in _rows(data.get("series") or [], start, end) if r.get("longs_usd_million") is not None]
    if not rows:
        raise ValueError("liquidations: nothing to draw in this window")
    shorts = [r["shorts_usd_million"] or 0.0 for r in rows]
    longs = [-(r["longs_usd_million"] or 0.0) for r in rows]
    figure, axes = new_figure(2.3)
    with plt.rc_context(theme.RC):
        xs = list(range(len(rows)))
        up = axes.bar(xs, shorts, 0.72, color=SEA, zorder=3)
        down = axes.bar(xs, longs, 0.72, color=TERRACOTTA, zorder=3)
        axes.axhline(0, color=INK, linewidth=0.8, zorder=4)
        _y_ticks(axes, min(longs + [0.0]), max(shorts + [0.0]), lambda v: f"${abs(v):,.0f}M" if v else "0", zero=0.0)
        _day_ticks(axes, [r["date"] for r in rows])
        legend_below(figure, [(up, "shorts closed by force (forced buying)"),
                              (down, "longs closed by force (forced selling)")], ncol=1)
    return finish(figure, "liquidations")


CHARTS: dict[str, ChartSpec] = {
    "price_vs_cost_basis": ChartSpec("price_vs_cost_basis", _loader(bitcoin_chain.cost_basis), draw_price_vs_cost_basis,
                                     variants=("mvrv",), default_days=365),
    "exchange_flows": ChartSpec("exchange_flows", _loader(bitcoin_chain.exchange_flows), draw_exchange_flows,
                                variants=("balance",), default_days=90),
    "stablecoin_supply": ChartSpec("stablecoin_supply", _load_stablecoins, draw_stablecoin_supply,
                                   variants=("weekly_change", "all_chains"), default_days=180),
    "eth_btc": ChartSpec("eth_btc", _loader(ethereum.eth_btc), draw_eth_btc, default_days=180),
    "etf_flows": ChartSpec("etf_flows", _loader(flows.etf_flows), draw_etf_flows, variants=("cumulative",), default_days=60),
    "coinbase_premium": ChartSpec("coinbase_premium", _loader(flows.coinbase_premium), draw_coinbase_premium,
                                  default_days=180),
    "funding_oi": ChartSpec("funding_oi", _load_funding_oi, draw_funding_oi, default_days=30),
    "long_short": ChartSpec("long_short", _load_long_short, draw_long_short, default_days=30),
    "liquidations": ChartSpec("liquidations", _loader(derivatives.liquidations), draw_liquidations, default_days=30),
}
