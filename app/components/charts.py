"""Plotly chart builders — the app's single visual system.

Every chart on every page comes from here so the whole app reads as one surface.

Color rules (dataviz-validated, do not eyeball new colors):

* **Semantic** (polarity/status): ``BULL``/``BEAR``/``NEUTRAL`` — used wherever a
  color *means* direction (donut, candles, gauges, bias chips). Checked >= 3:1
  against the navy surface (bear 4.13:1 is the floor case).
* **Categorical** (identity): ``CATEGORICAL`` — exactly the baselines bar chart's
  four series, in fixed order (simulation, xgboost, always-up, persistence).
  Validated on ``#0A2342``: lightness band, chroma, CVD ΔE 8.5 worst pair,
  normal-vision 16.1, contrast — all pass. Never reorder, never cycle.
* Text always wears text colors (``INK``/``INK_MUTED``), never a series color.

Nullable inputs follow the repo-wide rule: ``None`` renders as "n/a", never 0.
"""
from __future__ import annotations

import math

import plotly.graph_objects as go

# ── Surface & ink (mirror .streamlit/config.toml) ────────────────────────────
SURFACE = "#0A2342"
SURFACE_CARD = "#0E2F52"
INK = "#F2F5F9"
INK_MUTED = "#9FB0C3"
GRID = "rgba(159, 176, 195, 0.16)"
GOLD = "#E6B33D"

# ── Semantic (polarity) ──────────────────────────────────────────────────────
BULL = "#27AE60"
BEAR = "#E74C3C"
NEUTRAL = "#8B94A3"

BIAS_COLORS = {"bullish": BULL, "bearish": BEAR, "neutral": NEUTRAL}
ACTION_COLORS = {"BUY": BULL, "SELL": BEAR, "HOLD": NEUTRAL}
EMOTION_COLORS = {"greed": BULL, "fear": BEAR, "uncertainty": GOLD, "neutral": NEUTRAL}

# ── Categorical (identity) — validated fixed order, never cycled ─────────────
CATEGORICAL = {
    "Simulation": "#B98420",
    "XGBoost": "#3E8CCB",
    "Always-UP": "#1FA379",
    "Persistence": "#B173B5",
}

# ── Engine states (plan 008) — semantic polarity, contrast-checked on #0A2342 ─
# Buy-side wears greens, sell-side reds, inactive states stay quiet. The "hot"
# states reuse BULL/BEAR; the "quiet" ones are dimmer variants (accumulating
# #1E8449 3.3:1, exiting #B5564C 3.3:1, holding #3E8CCB 4.4:1 — all >= 3:1).
# Keys follow ai/engine STATE_ORDER; a test pins the two against each other
# without charts.py ever importing the engine.
STATE_COLORS = {
    "watching": NEUTRAL,
    "accumulating": "#1E8449",
    "fomo_buying": BULL,
    "holding": "#3E8CCB",
    "exiting": "#B5564C",
    "panic_selling": BEAR,
}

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


# ── Population pressure ──────────────────────────────────────────────────────

def pressure_donut(buy: float, sell: float, hold: float) -> go.Figure:
    """Buy/sell/hold split. Semantic colors + 2px surface gaps between slices."""
    fig = go.Figure(
        go.Pie(
            labels=["Buy", "Sell", "Hold"],
            values=[buy, sell, hold],
            hole=0.62,
            marker=dict(
                colors=[BULL, BEAR, NEUTRAL],
                line=dict(color=SURFACE, width=2),
            ),
            textinfo="label+percent",
            textfont=dict(color=INK, size=13),
            hovertemplate="%{label}: %{percent}<extra></extra>",
            sort=False,
            direction="clockwise",
        )
    )
    net = buy - sell
    fig.update_layout(
        **base_layout(showlegend=False, height=280),
        annotations=[
            dict(
                text=f"<b>{net:+.0%}</b><br><span style='font-size:11px;color:{INK_MUTED}'>net</span>",
                x=0.5, y=0.5, showarrow=False, font=dict(size=20, color=INK),
            )
        ],
    )
    return fig


def herding_gauge(direction: float | None, intensity: float | None) -> go.Figure:
    """Headcount herding: needle on −1..+1, bull/bear shaded arms."""
    fig = go.Figure()
    if direction is None:
        fig.add_annotation(
            text="n/a<br><span style='font-size:11px'>not measured</span>",
            x=0.5, y=0.5, showarrow=False, font=dict(size=18, color=INK_MUTED),
        )
        fig.update_layout(**base_layout(height=230, xaxis_visible=False, yaxis_visible=False))
        return fig

    fig.add_trace(
        go.Indicator(
            mode="gauge+number",
            value=direction,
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
                text=f"intensity {_fmt(intensity, 2)}",
                font=dict(size=12, color=INK_MUTED),
            ),
        )
    )
    fig.update_layout(**base_layout(height=230))
    return fig


def personality_impact_bars(decisions) -> go.Figure:
    """market_impact per personality, bar colored by its action (semantic)."""
    names = [d.personality_type.value.replace("_", " ").title() for d in decisions]
    impacts = [d.market_impact for d in decisions]
    actions = [d.action.value for d in decisions]
    fig = go.Figure(
        go.Bar(
            x=impacts,
            y=names,
            orientation="h",
            marker=dict(
                color=[ACTION_COLORS.get(a, NEUTRAL) for a in actions],
                line=dict(color=SURFACE, width=2),
            ),
            text=[f"{a} · {i:.3f}" for a, i in zip(actions, impacts)],
            textposition="outside",
            textfont=dict(color=INK_MUTED, size=11),
            hovertemplate="%{y}: impact %{x:.3f}<extra></extra>",
        )
    )
    fig.update_layout(
        **base_layout(height=270, showlegend=False),
        xaxis_title="market impact (capital share × confidence)",
    )
    fig.update_yaxes(autorange="reversed")
    return fig


def scenario_bars(scenarios) -> go.Figure:
    """Probability per scenario, colored by polarity of the price target."""
    order = sorted(scenarios, key=lambda s: -s.probability)
    labels = [s.scenario_type.value.title() for s in order]
    probs = [s.probability for s in order]
    colors = [BULL if s.price_target_pct > 0 else BEAR if s.price_target_pct < 0 else NEUTRAL
              for s in order]
    fig = go.Figure(
        go.Bar(
            x=probs,
            y=labels,
            orientation="h",
            marker=dict(color=colors, line=dict(color=SURFACE, width=2)),
            text=[f"{p:.0%} · target {s.price_target_pct:+.1f}%" for p, s in zip(probs, order)],
            textposition="outside",
            textfont=dict(color=INK_MUTED, size=11),
            hovertemplate="%{y}: %{x:.0%}<extra></extra>",
        )
    )
    fig.update_layout(
        **base_layout(
            height=60 + 52 * len(order),
            showlegend=False,
            xaxis=dict(range=[0, 1.15], tickformat=".0%"),
        ),
    )
    fig.update_yaxes(autorange="reversed")
    return fig


# ── Track record ─────────────────────────────────────────────────────────────

def baselines_bar(
    simulation: float | None,
    xgboost: float | None,
    always_up: float | None,
    persistence: float | None,
    persistence_n: int,
    n_days: int,
    xgboost_n: int | None = None,
) -> go.Figure:
    """Hit rate vs the three baselines — the validated categorical palette.

    Series with no measurable rate are *omitted*, not drawn as zero. Each bar
    carries its own denominator: XGBoost and persistence can legitimately cover
    fewer days than the simulation, and a bar without its n is not a comparison.
    """
    entries = [
        ("Simulation", simulation, f"{n_days} days"),
        ("XGBoost", xgboost, f"{n_days if xgboost_n is None else xgboost_n} days"),
        ("Always-UP", always_up, f"{n_days} days"),
        ("Persistence", persistence, f"{persistence_n} days"),
    ]
    drawn = [(name, val, sub) for name, val, sub in entries if val is not None]
    fig = go.Figure(
        go.Bar(
            x=[name for name, _, _ in drawn],
            y=[val for _, val, _ in drawn],
            marker=dict(
                color=[CATEGORICAL[name] for name, _, _ in drawn],
                line=dict(color=SURFACE, width=2),
            ),
            text=[f"{val:.0%}" for _, val, _ in drawn],
            textposition="outside",
            textfont=dict(color=INK, size=13),
            customdata=[sub for _, _, sub in drawn],
            hovertemplate="%{x}: %{y:.1%} (%{customdata})<extra></extra>",
            width=0.55,
        )
    )
    fig.add_hline(y=0.5, line_dash="dot", line_color=INK_MUTED, opacity=0.6,
                  annotation_text="coin flip", annotation_font_color=INK_MUTED)
    fig.update_layout(
        **base_layout(
            height=320,
            showlegend=False,
            yaxis=dict(range=[0, 1.08], tickformat=".0%"),
        ),
    )
    missing = [name for name, val, _ in entries if val is None]
    if missing:
        fig.add_annotation(
            text=f"not measurable: {', '.join(missing)}",
            xref="paper", yref="paper", x=1, y=1.08, showarrow=False,
            font=dict(size=11, color=INK_MUTED),
        )
    return fig


def calibration_chart(buckets) -> go.Figure:
    """Mean confidence vs observed accuracy per bucket; y=x is perfect calibration.

    Empty buckets are skipped entirely — a 0.0 point would bend the curve into a lie.
    """
    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=[0, 1], y=[0, 1], mode="lines",
            line=dict(color=INK_MUTED, dash="dot", width=1.5),
            name="perfect calibration", hoverinfo="skip",
        )
    )
    filled = [b for b in buckets if b.n > 0 and b.observed_accuracy is not None]
    if filled:
        fig.add_trace(
            go.Scatter(
                x=[b.mean_confidence for b in filled],
                y=[b.observed_accuracy for b in filled],
                mode="markers+text",
                marker=dict(size=[max(10, min(26, 8 + 3 * b.n)) for b in filled],
                            color=GOLD, line=dict(color=SURFACE, width=2)),
                text=[f"n={b.n}" for b in filled],
                textposition="top center",
                textfont=dict(color=INK_MUTED, size=11),
                name="observed",
                hovertemplate=("confidence %{x:.0%} → accuracy %{y:.0%}"
                               "<br>%{text}<extra></extra>"),
            )
        )
    fig.update_layout(
        **base_layout(
            height=340,
            xaxis=dict(title="stated confidence", range=[0, 1.02], tickformat=".0%"),
            yaxis=dict(title="observed accuracy", range=[0, 1.05], tickformat=".0%"),
        ),
    )
    return fig


def cumulative_hit_rate(days) -> go.Figure:
    """Running hit rate over the evaluated days, oldest first."""
    ordered = sorted(days, key=lambda d: d.simulation_date)
    dates, rates, hits = [], [], 0
    for i, day in enumerate(ordered, start=1):
        hits += 1 if day.hit else 0
        dates.append(day.simulation_date)
        rates.append(hits / i)
    fig = go.Figure(
        go.Scatter(
            x=dates, y=rates, mode="lines+markers",
            line=dict(color=GOLD, width=2),
            marker=dict(
                size=9,
                color=[BULL if d.hit else BEAR for d in ordered],
                line=dict(color=SURFACE, width=2),
            ),
            hovertemplate=("%{x|%Y-%m-%d}: running %{y:.0%}"
                           "<br>%{customdata}<extra></extra>"),
            customdata=[f"{d.predicted} vs {d.realized} ({d.pct_change:+.2f}%)"
                        for d in ordered],
        )
    )
    fig.add_hline(y=0.5, line_dash="dot", line_color=INK_MUTED, opacity=0.6)
    fig.update_layout(
        **base_layout(
            height=300,
            showlegend=False,
            yaxis=dict(range=[0, 1.05], tickformat=".0%"),
        ),
    )
    return fig


def candles_with_verdicts(prices, days, window: int = 60) -> go.Figure:
    """Candlestick tail with ✓/✗ markers on each evaluated day."""
    tail = prices[-window:]
    fig = go.Figure(
        go.Candlestick(
            x=[p.date for p in tail],
            open=[p.open for p in tail],
            high=[p.high for p in tail],
            low=[p.low for p in tail],
            close=[p.close for p in tail],
            increasing=dict(line=dict(color=BULL, width=1.4), fillcolor=BULL),
            decreasing=dict(line=dict(color=BEAR, width=1.4), fillcolor=BEAR),
            name="price",
        )
    )
    by_date = {p.date: p for p in tail}
    marked = [d for d in days if d.simulation_date in by_date]
    if marked:
        fig.add_trace(
            go.Scatter(
                x=[d.simulation_date for d in marked],
                y=[by_date[d.simulation_date].high * 1.012 for d in marked],
                mode="text",
                text=["✓" if d.hit else "✗" for d in marked],
                textfont=dict(
                    size=15,
                    color=[BULL if d.hit else BEAR for d in marked],
                ),
                name="verdict",
                hovertemplate=("%{x|%Y-%m-%d}: predicted %{customdata}<extra></extra>"),
                customdata=[f"{d.predicted}, realized {d.realized}" for d in marked],
            )
        )
    fig.update_layout(
        **base_layout(
            height=380,
            showlegend=False,
            xaxis=dict(rangeslider_visible=False),
        ),
    )
    return fig


# ── Market metrics ───────────────────────────────────────────────────────────

def returns_histogram(closes: list[float]) -> go.Figure:
    """Log-return distribution vs the normal fit — fat tails made visible."""
    rets = [math.log(b / a) for a, b in zip(closes, closes[1:]) if a > 0 and b > 0]
    if len(rets) < 2:
        fig = go.Figure()
        fig.add_annotation(text="n/a — not enough history", x=0.5, y=0.5,
                           showarrow=False, font=dict(color=INK_MUTED))
        fig.update_layout(**base_layout(height=300, xaxis_visible=False, yaxis_visible=False))
        return fig
    mu = sum(rets) / len(rets)
    sigma = math.sqrt(sum((r - mu) ** 2 for r in rets) / (len(rets) - 1))
    fig = go.Figure(
        go.Histogram(
            x=rets, histnorm="probability density", nbinsx=40,
            marker=dict(color="rgba(62, 140, 203, 0.55)",
                        line=dict(color=SURFACE, width=1)),
            name="log returns",
            hovertemplate="return %{x:.4f}: density %{y:.1f}<extra></extra>",
        )
    )
    if sigma > 0:
        span = max(abs(min(rets)), abs(max(rets)))
        xs = [(-span + i * span / 60) for i in range(121)]
        ys = [math.exp(-((x - mu) ** 2) / (2 * sigma**2)) / (sigma * math.sqrt(2 * math.pi))
              for x in xs]
        fig.add_trace(
            go.Scatter(x=xs, y=ys, mode="lines", name="normal fit",
                       line=dict(color=GOLD, width=2), hoverinfo="skip")
        )
    fig.update_layout(
        **base_layout(height=320),
        xaxis_title="daily log return",
    )
    return fig


def drift_contributions(contributions) -> go.Figure:
    """Which metric moved the recent window away from the full history."""
    top = contributions[:6]
    fig = go.Figure(
        go.Bar(
            x=[c.contribution for c in top],
            y=[c.metric for c in top],
            orientation="h",
            marker=dict(color="#3E8CCB", line=dict(color=SURFACE, width=2)),
            text=[f"{c.contribution:.4f}" for c in top],
            textposition="outside",
            textfont=dict(color=INK_MUTED, size=11),
            hovertemplate=("%{y}: recent %{customdata[0]:.4f} vs full %{customdata[1]:.4f}"
                           "<extra></extra>"),
            customdata=[(c.model_value, c.real_value) for c in top],
        )
    )
    fig.update_layout(**base_layout(height=60 + 42 * len(top), showlegend=False))
    fig.update_yaxes(autorange="reversed")
    return fig


# ── Population engine (plan 008) ─────────────────────────────────────────────

def _empty_figure(message: str, height: int) -> go.Figure:
    fig = go.Figure()
    fig.add_annotation(text=message, x=0.5, y=0.5, showarrow=False,
                       font=dict(color=INK_MUTED))
    fig.update_layout(**base_layout(height=height, xaxis_visible=False, yaxis_visible=False))
    return fig


def engine_price_paths(paths: list[list[float]], seeds: list[int]) -> go.Figure:
    """Simulated price per step, one line per seed; the first seed leads in gold."""
    if not paths:
        return _empty_figure("n/a — no runs", 320)
    fig = go.Figure()
    for path, seed in zip(paths[1:], seeds[1:]):
        fig.add_trace(
            go.Scatter(
                x=list(range(len(path))), y=path, mode="lines",
                line=dict(color="rgba(159, 176, 195, 0.45)", width=1.2),
                name=f"seed {seed}",
                hovertemplate=f"seed {seed} · step %{{x}}: %{{y:.2f}}<extra></extra>",
            )
        )
    lead = paths[0]
    fig.add_trace(
        go.Scatter(
            x=list(range(len(lead))), y=lead, mode="lines",
            line=dict(color=GOLD, width=2.2),
            name=f"seed {seeds[0]}",
            hovertemplate=f"seed {seeds[0]} · step %{{x}}: %{{y:.2f}}<extra></extra>",
        )
    )
    fig.update_layout(
        **base_layout(height=340, showlegend=len(paths) > 1),
        xaxis_title="step",
        yaxis_title="price",
    )
    return fig


def state_fractions_area(fractions: list[list[float]], state_names: list[str]) -> go.Figure:
    """Capital-weighted crowd split per step — stacked area over the 6 states."""
    if not fractions:
        return _empty_figure("n/a — no runs", 300)
    steps = list(range(len(fractions)))
    fig = go.Figure()
    for idx, name in enumerate(state_names):
        label = name.replace("_", " ")
        fig.add_trace(
            go.Scatter(
                x=steps,
                y=[row[idx] for row in fractions],
                mode="lines",
                stackgroup="one",
                line=dict(width=0.5, color=STATE_COLORS.get(name, NEUTRAL)),
                fillcolor=STATE_COLORS.get(name, NEUTRAL),
                name=label,
                hovertemplate=f"{label} · step %{{x}}: %{{y:.0%}}<extra></extra>",
            )
        )
    fig.update_layout(
        **base_layout(
            height=300,
            xaxis_title="step",
            yaxis=dict(range=[0, 1], tickformat=".0%"),
        ),
    )
    return fig


def herding_strip(direction: list[float], intensity: list[float]) -> go.Figure:
    """Signed herding per step: direction × intensity, bull above 0, bear below."""
    if not direction:
        return _empty_figure("n/a — no runs", 160)
    signed = [d * i for d, i in zip(direction, intensity)]
    fig = go.Figure(
        go.Bar(
            x=list(range(len(signed))),
            y=signed,
            marker=dict(color=[BULL if v >= 0 else BEAR for v in signed]),
            hovertemplate="step %{x}: %{y:+.2f}<extra></extra>",
        )
    )
    fig.update_layout(
        **base_layout(
            height=170,
            showlegend=False,
            bargap=0,
            yaxis=dict(range=[-1, 1]),
            xaxis_title="step",
        ),
    )
    return fig


# ── GA calibration (plan 009) ────────────────────────────────────────────────
# Two-series identity colors: the calibrated θ leads in GOLD, the tuned default
# wears the muted blue already validated for "holding"/drift bars (#3E8CCB,
# 4.4:1 on the navy surface). No new colors.

GA_CALIBRATED = GOLD
GA_DEFAULT = "#3E8CCB"


def ga_convergence(
    generations: list[int], best: list[float], mean: list[float]
) -> go.Figure:
    """Best (gold) and mean (muted) fitness per generation — lower is better."""
    if not generations:
        return _empty_figure("n/a — no generations logged yet", 320)
    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=generations, y=mean, mode="lines",
            line=dict(color="rgba(159, 176, 195, 0.55)", width=1.5),
            name="population mean",
            hovertemplate="gen %{x}: mean %{y:.4f}<extra></extra>",
        )
    )
    fig.add_trace(
        go.Scatter(
            x=generations, y=best, mode="lines+markers",
            line=dict(color=GA_CALIBRATED, width=2.2),
            marker=dict(size=6, color=GA_CALIBRATED, line=dict(color=SURFACE, width=1)),
            name="best",
            hovertemplate="gen %{x}: best %{y:.4f}<extra></extra>",
        )
    )
    fig.update_layout(
        **base_layout(height=340),
        xaxis_title="generation",
        yaxis_title="fitness (stylized-facts distance)",
    )
    return fig


def fitness_comparison(
    calibrated_in: float | None,
    default_in: float | None,
    calibrated_out: float | None,
    default_out: float | None,
) -> go.Figure:
    """Calibrated vs default θ on both windows — out-of-sample is the verdict."""
    if calibrated_in is None or default_in is None:
        return _empty_figure("n/a — no walk-forward report", 320)
    windows = ["in-sample (A)", "out-of-sample (B)"]
    fig = go.Figure()
    fig.add_trace(
        go.Bar(
            x=windows, y=[calibrated_in, calibrated_out],
            marker=dict(color=GA_CALIBRATED, line=dict(color=SURFACE, width=2)),
            text=[_fmt(calibrated_in, 4), _fmt(calibrated_out, 4)],
            textposition="outside", textfont=dict(color=INK, size=12),
            name="calibrated θ",
            hovertemplate="%{x} · calibrated: %{y:.4f}<extra></extra>",
        )
    )
    fig.add_trace(
        go.Bar(
            x=windows, y=[default_in, default_out],
            marker=dict(color=GA_DEFAULT, line=dict(color=SURFACE, width=2)),
            text=[_fmt(default_in, 4), _fmt(default_out, 4)],
            textposition="outside", textfont=dict(color=INK, size=12),
            name="tuned default θ",
            hovertemplate="%{x} · default: %{y:.4f}<extra></extra>",
        )
    )
    fig.update_layout(
        **base_layout(height=340, bargap=0.35),
        yaxis_title="fitness (lower is better)",
    )
    return fig


def distance_contributions(
    calibrated: dict[str, float], default: dict[str, float] | None = None
) -> go.Figure:
    """Which stylized fact drives each θ's remaining distance (out-of-sample)."""
    if not calibrated:
        return _empty_figure("n/a — no contributions", 300)
    metrics = sorted(calibrated, key=lambda m: -calibrated[m])
    fig = go.Figure(
        go.Bar(
            x=[calibrated[m] for m in metrics],
            y=metrics,
            orientation="h",
            marker=dict(color=GA_CALIBRATED, line=dict(color=SURFACE, width=2)),
            name="calibrated θ",
            hovertemplate="%{y} · calibrated: %{x:.4f}<extra></extra>",
        )
    )
    if default:
        fig.add_trace(
            go.Bar(
                x=[default.get(m) for m in metrics],
                y=metrics,
                orientation="h",
                marker=dict(color=GA_DEFAULT, line=dict(color=SURFACE, width=2)),
                name="tuned default θ",
                hovertemplate="%{y} · default: %{x:.4f}<extra></extra>",
            )
        )
    fig.update_layout(
        **base_layout(height=80 + 46 * len(metrics), barmode="group"),
        xaxis_title="weighted contribution to distance",
    )
    fig.update_yaxes(autorange="reversed")
    return fig
