"""Track Record — the anti-black-box page. Reads persisted rows only ($0).

Renders ``TrackRecordReport`` with everything the CLI prints: provenance
(what was excluded and why), baselines on the identical day set, calibration,
and the sample-size caveat. A bare accuracy number is the thing this product
exists to replace — this page never shows one.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

import streamlit as st

from app.components import charts
from app.components.ui import credibility_caveat, page_setup, zero_cost_footer
from app.services import get_prices, get_simulations, get_symbols, get_track_record
from core.domain.evaluation import MIN_CREDIBLE_SAMPLE

page_setup("Track Record", "🎯")
st.title("Track Record")
st.caption(
    "Every accuracy number on this page carries its baselines, its denominator, and its "
    "exclusions — that is the point."
)

# ── Controls (mirror the evaluate CLI flags) ─────────────────────────────────
symbols = get_symbols()
symbol = st.sidebar.selectbox("Symbol", symbols, index=0)
bias_choice = st.sidebar.radio(
    "Verdict scored", ["short-term (1d)", "medium-term (7d)"],
    help="Short-term bias answers 'the next 1-2 daily closes'; medium-term "
    "answers '~1 week'. The horizon below defaults to match — scoring a bias "
    "against a horizon it never claimed is a category error (plan 012).",
)
bias_field = "medium" if bias_choice.startswith("medium") else "short"
horizon = st.sidebar.slider(
    "Horizon (days)", 1, 7, 7 if bias_field == "medium" else 1
)
all_runs = st.sidebar.toggle(
    "Score all runs per day", value=False,
    help="Default keeps the latest run per day — same-day runs genuinely disagree, "
    "and scoring both would double-count the day.",
)
engines = sorted({r.engine_version for r in get_simulations(symbol)})
engine_choice = st.sidebar.selectbox(
    "Engine version", ["newest only"] + engines + ["mix all (not comparable)"],
    help="Prompt changes between engine versions make hit rates non-equivalent; "
    "the default scores only the newest engine.",
)

report = get_track_record(
    symbol,
    horizon_days=horizon,
    latest_run_only=not all_runs,
    engine_version=None if engine_choice in ("newest only", "mix all (not comparable)") else engine_choice,
    all_engines=engine_choice == "mix all (not comparable)",
    bias_field=bias_field,
)

if report is None:
    st.info(f"No simulation runs stored for **{symbol}** yet.")
    zero_cost_footer()
    st.stop()

if not report.is_statistically_credible:
    credibility_caveat(report.n_evaluated, MIN_CREDIBLE_SAMPLE)
if engine_choice == "mix all (not comparable)" and len(report.engine_versions) > 1:
    st.error(
        "Mixing engine versions: prompt and aggregation changes make these hit rates "
        "non-equivalent. Read them as history, not as one number."
    )

# ── Provenance first — the exclusions ARE the feature ────────────────────────
st.subheader("How the evaluated set was narrowed")
p1, p2, p3, p4, p5 = st.columns(5)
p1.metric("Runs available", report.n_runs_available)
p2.metric("Excluded (engine)", report.n_runs_excluded_by_engine,
          help="Runs from older engine versions — not comparable after prompt changes.")
p3.metric("Superseded", report.n_runs_superseded,
          help="Older runs of a day dropped by the one-run-per-day policy.")
p4.metric("Not yet scoreable", report.n_skipped_no_realized_price,
          help="No realized close yet — tomorrow's data scores today's run.")
p5.metric("Evaluated days", report.n_evaluated)
st.caption(f"Engines scored: {', '.join(report.engine_versions) or 'n/a'} · "
           f"{report.bias_field}-term bias · threshold ±{report.threshold_pct:.2f}% · "
           f"horizon {report.horizon_days}d")

# ── Headline + baselines ─────────────────────────────────────────────────────
st.divider()
h1, h2 = st.columns(2)
h1.metric("Hit rate", "n/a" if report.hit_rate is None else f"{report.hit_rate:.0%}",
          help=f"{report.n_evaluated} evaluated days")
h2.metric(
    "Directional hit rate",
    "n/a" if report.directional_hit_rate is None else f"{report.directional_hit_rate:.0%}",
    help=f"{report.n_directional} days — realized-NEUTRAL days excluded so a flat market "
    "can't flatter a permanently-neutral forecaster.",
)

st.subheader("Against the baselines — identical day set")
st.plotly_chart(
    charts.baselines_bar(
        report.hit_rate,
        report.baselines.xgboost,
        report.baselines.always_up,
        report.baselines.persistence,
        report.baselines.persistence_n,
        report.n_evaluated,
        report.baselines.xgboost_n,
    ),
    config={"displayModeBar": False},
)
if report.baselines.xgboost_n < report.n_evaluated:
    st.caption(
        f"XGBoost is scored on {report.baselines.xgboost_n} of "
        f"{report.n_evaluated} days: "
        f"{report.n_evaluated - report.baselines.xgboost_n} run(s) stored no "
        "prediction to echo (the numeric engine trains no ML model), and a "
        "missing prediction is excluded rather than counted as a NEUTRAL call."
    )

# ── Calibration + cumulative ─────────────────────────────────────────────────
cal_col, cum_col = st.columns(2, gap="large")
with cal_col:
    st.subheader("Calibration")
    st.caption("Does 80% confidence mean 80% accuracy? Points above the line = underconfident.")
    st.plotly_chart(charts.calibration_chart(report.calibration),
                    config={"displayModeBar": False})
with cum_col:
    st.subheader("Cumulative hit rate")
    st.caption("Running accuracy as days get scored, oldest first.")
    if report.days:
        st.plotly_chart(charts.cumulative_hit_rate(report.days),
                        config={"displayModeBar": False})
    else:
        st.info("No scored days yet.")

# ── Price context ────────────────────────────────────────────────────────────
if report.days:
    st.subheader("Verdicts on the chart")
    st.caption("✓/✗ marks each evaluated day's prediction against what price actually did.")
    st.plotly_chart(
        charts.candles_with_verdicts(get_prices(symbol), report.days),
        config={"displayModeBar": False},
    )

# ── Per-bias breakdown + audit trail ─────────────────────────────────────────
st.subheader("By predicted bias")
st.dataframe(
    [
        {
            "Bias": row.bias,
            "Days": row.n,
            "Hits": row.hits,
            "Hit rate": "n/a" if row.hit_rate is None else f"{row.hit_rate:.0%}",
        }
        for row in report.bias_breakdown
    ],
    hide_index=True,
)

with st.expander(f"Per-day audit trail ({len(report.days)} scored days)"):
    st.dataframe(
        [
            {
                "Date": str(d.simulation_date),
                "Predicted": d.predicted,
                "Realized": d.realized,
                "Move": f"{d.pct_change:+.2f}%",
                "Confidence": f"{d.confidence:.0%}",
                "Hit": "✓" if d.hit else "✗",
                "XGBoost said": d.ml_prediction or "—",
                "Run": str(d.run_id)[:8],
            }
            for d in sorted(report.days, key=lambda x: x.simulation_date, reverse=True)
        ],
        hide_index=True,
    )

zero_cost_footer()
