"""Plotly chart builders — the app's single visual system.

Every chart on every page comes from here so the whole app reads as one surface.

Color rules (dataviz-validated, do not eyeball new colors):

* **Semantic** (polarity/status): ``BULL``/``BEAR``/``NEUTRAL`` — used wherever a
  color *means* direction (gauge arms, verdict chips, action chips). Checked
  >= 3:1 against the navy surface (bear 4.13:1 is the floor case).
* **Series** (identity): ``SERIES_CROWD`` (teal) and ``SERIES_BENCH`` (gold) are
  the two categorical hues, assigned in fixed order — crowd first, benchmark
  second. Validated 2026-09-18 against the dark surface ``#0B1220``: lightness
  band 0.48–0.67, protan ΔE 13.3, normal-vision ΔE 18.8, contrast >= 3:1. A
  third series never gets a new hue; it becomes another chart.
* Text always wears text colors (``INK``/``INK_MUTED``), never a series color.

Nullable inputs follow the repo-wide rule: ``None`` renders as "n/a", never 0.
"""
from __future__ import annotations

from datetime import date

import plotly.graph_objects as go

# ── Surface & ink (mirror .streamlit/config.toml) ────────────────────────────
SURFACE = "#0B1220"
SURFACE_CARD = "#0F1A2E"
INK = "#E8EEFC"
INK_MUTED = "#9FB0C3"
GRID = "rgba(159, 176, 195, 0.16)"
GOLD = "#E6B33D"

# ── Semantic (polarity) ──────────────────────────────────────────────────────
BULL = "#27AE60"
BEAR = "#E74C3C"
NEUTRAL = "#8B94A3"

BIAS_COLORS = {"bullish": BULL, "bearish": BEAR, "neutral": NEUTRAL}
ACTION_COLORS = {"BUY": BULL, "SELL": BEAR, "HOLD": NEUTRAL}
# The ledger's derived moods (core/crowd/ledger.py::_mood): polarity only.
MOOD_COLORS = {
    "euphoric": BULL, "confident": BULL,
    "anxious": BEAR, "regretful": BEAR, "burned": BEAR,
    "neutral": NEUTRAL,
}

# ── Series (identity), fixed order: crowd, then benchmark ────────────────────
SERIES_CROWD = "#0FA592"
SERIES_BENCH = "#B8860B"

FONT = dict(family="'Segoe UI', 'Helvetica Neue', sans-serif", color=INK, size=13)


def _fmt(value: float | None, digits: int = 3) -> str:
    return "n/a" if value is None else f"{value:.{digits}f}"


def base_layout(**overrides) -> dict:
    """Shared layout: transparent over the navy page, recessive grid, no clutter.

    ``xaxis``/``yaxis`` overrides are merged into the recessive-grid defaults
    (not replaced), so callers can set a range or tickformat without losing the
    grid styling — and without colliding with the defaults in ``update_layout``.
    """
    layout = dict(
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=FONT,
        margin=dict(l=10, r=10, t=36, b=10),
        xaxis=dict(gridcolor=GRID, zerolinecolor=GRID, linecolor=GRID),
        yaxis=dict(gridcolor=GRID, zerolinecolor=GRID, linecolor=GRID),
        hoverlabel=dict(bgcolor=SURFACE_CARD, font=dict(color=INK, size=12)),
        legend=dict(bgcolor="rgba(0,0,0,0)", orientation="h", yanchor="bottom", y=1.02),
    )
    for axis in ("xaxis", "yaxis"):
        if axis in overrides:
            merged = dict(layout[axis])
            merged.update(overrides.pop(axis))
            layout[axis] = merged
    layout.update(overrides)
    return layout


# ── Today: herding ───────────────────────────────────────────────────────────

def herding_gauge(headcount: float | None, capital: float | None) -> go.Figure:
    """Headcount herding: needle on −1..+1, bull/bear shaded arms; capital herding as subtitle."""
    fig = go.Figure()
    if headcount is None:
        fig.add_annotation(
            text="n/a<br><span style='font-size:11px'>not measured</span>",
            x=0.5, y=0.5, showarrow=False, font=dict(size=18, color=INK_MUTED),
        )
        fig.update_layout(**base_layout(height=230, xaxis_visible=False, yaxis_visible=False))
        return fig

    fig.add_trace(
        go.Indicator(
            mode="gauge+number",
            value=headcount,
            number=dict(valueformat="+.2f", font=dict(size=30, color=INK)),
            gauge=dict(
                axis=dict(
                    range=[-1, 1], tickvals=[-1, -0.5, 0, 0.5, 1],
                    tickcolor=INK_MUTED, tickfont=dict(color=INK_MUTED, size=11),
                ),
                bar=dict(color=GOLD, thickness=0.28),
                bgcolor="rgba(0,0,0,0)",
                borderwidth=0,
                steps=[
                    dict(range=[-1, 0], color="rgba(231, 76, 60, 0.22)"),
                    dict(range=[0, 1], color="rgba(39, 174, 96, 0.22)"),
                ],
            ),
            title=dict(
                text=f"capital herding {_fmt(capital, 2)}",
                font=dict(size=12, color=INK_MUTED),
            ),
        )
    )
    fig.update_layout(**base_layout(height=230))
    return fig


# ── Record: equity over time ─────────────────────────────────────────────────

def _line(x: list[date], y: list[float], name: str, color: str) -> go.Scatter:
    return go.Scatter(
        x=x, y=y, name=name, mode="lines+markers",
        line=dict(color=color, width=2),
        marker=dict(size=8, color=color, line=dict(color=SURFACE, width=2)),
        hovertemplate="%{x|%Y-%m-%d}<br>" + name + " $%{y:,.0f}<extra></extra>",
    )


def crowd_vs_buy_and_hold(
    dates: list[date], crowd_equity: list[float], buy_and_hold_equity: list[float]
) -> go.Figure:
    """Crowd equity against the same starting money left in BTC. One axis, two series."""
    fig = go.Figure()
    fig.add_trace(_line(dates, crowd_equity, "Crowd", SERIES_CROWD))
    fig.add_trace(_line(dates, buy_and_hold_equity, "Buy-and-hold", SERIES_BENCH))
    if dates:
        for y, name, color in (
            (crowd_equity[-1], "Crowd", SERIES_CROWD),
            (buy_and_hold_equity[-1], "Buy-and-hold", SERIES_BENCH),
        ):
            fig.add_annotation(
                x=dates[-1], y=y, text=f"{name} ${y:,.0f}", showarrow=False,
                xanchor="left", xshift=10, font=dict(size=11, color=INK_MUTED),
            )
    fig.update_layout(
        **base_layout(
            height=340,
            hovermode="x unified",
            margin=dict(l=10, r=120, t=36, b=10),
            xaxis=dict(title=None, tickformat="%b %d", showspikes=True, spikecolor=GRID, spikethickness=1),
            yaxis=dict(title="equity, USD", tickprefix="$", tickformat=",.0f"),
        )
    )
    return fig


def market_maker_equity(dates: list[date], equity: list[float]) -> go.Figure:
    """The book's equity day by day. A single series: the title names it, no legend."""
    fig = go.Figure()
    fig.add_trace(_line(dates, equity, "Market-maker book", SERIES_CROWD))
    fig.update_layout(
        **base_layout(
            height=280,
            showlegend=False,
            hovermode="x unified",
            xaxis=dict(title=None, tickformat="%b %d", showspikes=True, spikecolor=GRID, spikethickness=1),
            yaxis=dict(title="book equity, USD", tickprefix="$", tickformat=",.0f", zeroline=True),
        )
    )
    return fig
