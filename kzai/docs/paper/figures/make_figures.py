"""Generate the figures for the post-mortem paper (docs/paper/main.typ).

Figure 1 pulls realized BTCUSDT closes from the live `prices` table (input
cache — survived the 2026-08-15 reset). Figures 2-5 are drawn from the
aggregate tables in docs/notes/2026-08-14-reality-audit.md, because the raw
`simulation_runs` rows they summarize were deleted by the reset migration
(20260815_0007) and the audit document is now the canonical record.

Run:  venv/Scripts/python.exe docs/paper/figures/make_figures.py
"""
from __future__ import annotations

import asyncio
import sys
from datetime import date
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO))
OUT = Path(__file__).resolve().parent

# --- palette (validated reference instance, light mode) ---------------------
BLUE = "#2a78d6"      # categorical slot 1 — the system under test / horizon 1d
ORANGE = "#eb6834"    # categorical slot 2 — second series / horizon 7d
RED = "#e34948"       # diverging warm pole — down / SELL
NEUTRAL = "#c3c2b7"   # baseline / axis — HOLD, baseline predictors
GRID = "#e1e0d9"
INK = "#0b0b0b"
INK2 = "#52514e"
MUTED = "#898781"

plt.rcParams.update({
    "font.family": "sans-serif",
    "font.size": 7.5,
    "axes.edgecolor": NEUTRAL,
    "axes.linewidth": 0.6,
    "axes.labelcolor": INK2,
    "xtick.color": MUTED,
    "ytick.color": MUTED,
    "xtick.labelsize": 7,
    "ytick.labelsize": 7,
    "text.color": INK,
    "svg.fonttype": "path",  # text as outlines — renders identically everywhere
    "figure.dpi": 200,
})

COL_W = 3.35   # single-column width (in) for a two-column A4 layout
FULL_W = 7.0


def _despine(ax, keep=("left", "bottom")):
    for side in ("top", "right", "left", "bottom"):
        ax.spines[side].set_visible(side in keep)


def _grid(ax, axis="y"):
    ax.grid(True, axis=axis, color=GRID, linewidth=0.5)
    ax.set_axisbelow(True)


# --------------------------------------------------------------------- fig 1
async def fetch_closes() -> tuple[list[date], list[float]]:
    from dotenv import load_dotenv
    load_dotenv(REPO.parent / ".env", override=True)
    from sqlalchemy import text
    from sqlalchemy.ext.asyncio import create_async_engine
    from core.config.settings import settings

    eng = create_async_engine(settings.database_url)
    async with eng.connect() as c:
        rows = (await c.execute(text(
            "select date, close from prices where symbol='BTCUSDT' "
            "and date between '2026-07-12' and '2026-08-13' order by date"
        ))).all()
    await eng.dispose()
    return [r[0] for r in rows], [float(r[1]) for r in rows]


def fig_market(dates, closes):
    import matplotlib.dates as mdates

    closes = np.asarray(closes)
    # dates[0] (Jul 12) exists only to give Jul 13 its return; the audit window
    # itself is Jul 13 -> Aug 13.
    rets = np.diff(closes) / closes[:-1] * 100.0
    rdates = dates[1:]

    fig, (ax1, ax2) = plt.subplots(
        2, 1, figsize=(FULL_W, 2.9), sharex=True,
        gridspec_kw={"height_ratios": [2, 1.2], "hspace": 0.12},
    )
    ax1.plot(rdates, closes[1:], color=BLUE, linewidth=1.4)
    ax1.set_ylabel("BTC close (USDT)")
    _despine(ax1)
    _grid(ax1)
    ax1.xaxis.set_major_locator(mdates.WeekdayLocator(byweekday=0))
    ax1.xaxis.set_major_formatter(mdates.DateFormatter("%b %d"))

    colors = [BLUE if r > 1 else RED if r < -1 else NEUTRAL for r in rets]
    ax2.bar(rdates, rets, color=colors, width=0.72)
    ax2.axhline(1, color=MUTED, linewidth=0.6, linestyle=(0, (3, 2)))
    ax2.axhline(-1, color=MUTED, linewidth=0.6, linestyle=(0, (3, 2)))
    ax2.axhline(0, color=NEUTRAL, linewidth=0.6)
    ax2.set_ylabel("daily return (%)")
    _despine(ax2)
    _grid(ax2)
    n_neutral = int(np.sum(np.abs(rets) <= 1))
    ax2.annotate(
        f"{n_neutral}/{len(rets)} days inside the ±1% band",
        xy=(0.99, 0.06), xycoords="axes fraction", ha="right",
        fontsize=7, color=INK2,
    )
    fig.savefig(OUT / "fig1_market.svg", bbox_inches="tight")
    plt.close(fig)


# --------------------------------------------------------------------- fig 2
def fig_hitrates():
    short = [
        ("always-NEUTRAL", 56.7), ("XGBoost baseline", 36.7),
        ("persistence", 33.3), ("always-UP", 20.0), ("simulation", 23.3),
    ]
    medium = [
        ("always-UP", 37.5), ("XGBoost baseline", 29.2),
        ("always-NEUTRAL", 25.0), ("persistence", 25.0), ("simulation", 16.7),
    ]
    fig, axes = plt.subplots(1, 2, figsize=(FULL_W, 1.9))
    for ax, data, title in (
        (axes[0], short, "short-term bias @ 1 day (n=30)"),
        (axes[1], medium, "medium-term bias @ 7 days (n=24)"),
    ):
        data = sorted(data, key=lambda t: t[1])
        names = [d[0] for d in data]
        vals = [d[1] for d in data]
        cols = [BLUE if n == "simulation" else NEUTRAL for n in names]
        bars = ax.barh(names, vals, color=cols, height=0.62)
        for b, v in zip(bars, vals):
            ax.annotate(f"{v:.1f}%", xy=(v + 1.2, b.get_y() + b.get_height() / 2),
                        va="center", fontsize=7, color=INK2)
        ax.set_xlim(0, 68)
        ax.set_title(title, fontsize=7.5, color=INK, loc="left")
        _despine(ax)
        _grid(ax, axis="x")
        ax.tick_params(axis="y", length=0)
    fig.tight_layout(w_pad=2.0)
    fig.savefig(OUT / "fig2_hitrates.svg", bbox_inches="tight")
    plt.close(fig)


# --------------------------------------------------------------------- fig 3
def fig_calibration():
    buckets = ["0.0–0.2", "0.2–0.4", "0.4–0.6", "0.6–1.0"]
    acc = [50.0, 0.0, 0.0, 0.0]
    n = [14, 6, 4, 6]
    fig, ax = plt.subplots(figsize=(COL_W, 1.9))
    bars = ax.bar(buckets, acc, color=BLUE, width=0.55)
    for b, a, k in zip(bars, acc, n):
        ax.annotate(f"{a:.0f}%\n(n={k})",
                    xy=(b.get_x() + b.get_width() / 2, max(a, 0) + 3),
                    ha="center", va="bottom", fontsize=7, color=INK2)
    ax.set_ylim(0, 70)
    ax.annotate("0 of 16 calls above 0.2 were correct",
                xy=(0.98, 0.92), xycoords="axes fraction", ha="right",
                fontsize=7, color=INK2)
    ax.set_xlabel("stated confidence")
    ax.set_ylabel("directional accuracy")
    _despine(ax)
    _grid(ax)
    ax.tick_params(axis="x", length=0)
    fig.savefig(OUT / "fig3_calibration.svg", bbox_inches="tight")
    plt.close(fig)


# --------------------------------------------------------------------- fig 4
def fig_correlations():
    signals = [
        ("herding_intensity", 0.265, 0.338),
        ("final_confidence", 0.265, 0.309),
        ("total_sell_pressure", 0.187, 0.265),
        ("total_buy_pressure", 0.060, 0.037),
        ("herding_direction", -0.090, -0.217),
        ("weighted_capital_flow", -0.099, -0.211),
        ("capital_weighted_herding", -0.131, -0.214),
    ]
    names = [s[0] for s in signals]
    r1 = [s[1] for s in signals]
    r7 = [s[2] for s in signals]
    y = np.arange(len(names))[::-1]

    fig, ax = plt.subplots(figsize=(COL_W, 2.3))
    ax.axvline(0, color=NEUTRAL, linewidth=0.8)
    ax.scatter(r1, y + 0.16, s=16, color=BLUE, zorder=3, label="@ 1 day")
    ax.scatter(r7, y - 0.16, s=18, facecolors="white", edgecolors=ORANGE,
               linewidths=1.1, zorder=3, label="@ 7 days")
    for yi in y:
        ax.axhline(yi, color=GRID, linewidth=0.4, zorder=1)
    ax.set_yticks(y, names, fontsize=6.6)
    ax.set_xlim(-0.55, 0.55)
    ax.set_xlabel("Pearson r vs forward return")
    ax.legend(frameon=False, fontsize=6.6, loc="lower left",
              handletextpad=0.2, borderaxespad=0.1)
    _despine(ax, keep=("bottom",))
    ax.tick_params(axis="y", length=0)
    fig.savefig(OUT / "fig4_correlations.svg", bbox_inches="tight")
    plt.close(fig)


# --------------------------------------------------------------------- fig 5
def fig_archetypes():
    # (name, BUY, HOLD, SELL) — % of 31 runs
    rows = [
        ("methodical_investor (30% cap.)", 0, 100, 0),
        ("whale_accumulator (35% cap.)", 3, 97, 0),
        ("speculator", 26, 61, 13),
        ("cautious_investor", 0, 58, 42),
        ("fomo_trader", 39, 45, 16),
        ("panic_seller", 0, 35, 65),
    ]
    names = [r[0] for r in rows][::-1]
    buy = np.array([r[1] for r in rows])[::-1]
    hold = np.array([r[2] for r in rows])[::-1]
    sell = np.array([r[3] for r in rows])[::-1]

    fig, ax = plt.subplots(figsize=(COL_W, 2.1))
    kw = dict(height=0.6, edgecolor="white", linewidth=1.2)
    ax.barh(names, buy, color=BLUE, label="BUY", **kw)
    ax.barh(names, hold, left=buy, color=NEUTRAL, label="HOLD", **kw)
    ax.barh(names, sell, left=buy + hold, color=RED, label="SELL", **kw)
    for i, (b, h, s) in enumerate(zip(buy, hold, sell)):
        if h >= 20:
            ax.annotate(f"{h:.0f}", xy=(b + h / 2, i), ha="center", va="center",
                        fontsize=6.6, color=INK2)
        if b >= 15:
            ax.annotate(f"{b:.0f}", xy=(b / 2, i), ha="center", va="center",
                        fontsize=6.6, color="white")
        if s >= 15:
            ax.annotate(f"{s:.0f}", xy=(b + h + s / 2, i), ha="center",
                        va="center", fontsize=6.6, color="white")
    ax.set_xlim(0, 100)
    ax.set_xlabel("share of 31 runs (%)")
    ax.legend(frameon=False, fontsize=6.6, ncols=3, loc="upper center",
              bbox_to_anchor=(0.5, 1.18))
    _despine(ax, keep=("bottom",))
    ax.tick_params(axis="y", length=0, labelsize=6.6)
    fig.savefig(OUT / "fig5_archetypes.svg", bbox_inches="tight")
    plt.close(fig)


if __name__ == "__main__":
    dates, closes = asyncio.run(fetch_closes())
    print(f"prices: {len(dates)} rows {dates[0]}..{dates[-1]}")
    fig_market(dates, closes)
    fig_hitrates()
    fig_calibration()
    fig_correlations()
    fig_archetypes()
    print("wrote 5 figures to", OUT)
