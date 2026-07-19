"""Market Metrics — stylized facts of the real market. Reads persisted rows only ($0).

The same statistics `main.py metrics --source db` prints, made visual: fat tails,
volatility clustering, tail indices, and how far the recent window has drifted
from the full history's fingerprint. Nullable metrics render "n/a" — a window too
short to support a statistic never fakes one.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

import streamlit as st

from app.components import charts
from app.components.ui import badge, na, page_setup, zero_cost_footer
from app.components.charts import BEAR, BULL, GOLD, NEUTRAL
from app.services import get_prices, get_stylized_facts, get_symbols

page_setup("Market Metrics", "📐")
st.title("Market Metrics")
st.caption(
    "Stylized facts — the statistical fingerprint a credible simulation must reproduce. "
    "This is the yardstick the M2 numeric engine will be scored against."
)

symbols = get_symbols()
symbol = st.sidebar.selectbox("Symbol", symbols, index=0)
window = st.sidebar.slider("Recent window (days)", 30, 180, 90, step=15)

facts = get_stylized_facts(symbol, window=window)
if facts is None:
    st.info(f"Not enough stored price history for **{symbol}**.")
    zero_cost_footer()
    st.stop()

recent, full, drift, rsi = facts
prices = get_prices(symbol)

# ── Regime strip ─────────────────────────────────────────────────────────────
r1, r2, r3, r4 = st.columns(4)
r1.metric("Closes stored", f"{len(prices)}")
r2.metric("RSI(14)", na(rsi, "{:.1f}"))
vol = recent.std_return
if vol is not None:
    vol_pct = vol * 100
    regime = "low" if vol_pct < 1.5 else "high" if vol_pct > 4.0 else "normal"
    regime_color = {"low": BULL, "normal": NEUTRAL, "high": BEAR}[regime]
    r3.metric("Daily σ (recent)", f"{vol_pct:.2f}%")
    with r4:
        st.markdown("**Vol regime**  \n" + badge(regime.upper(), regime_color),
                    unsafe_allow_html=True)
else:
    r3.metric("Daily σ (recent)", "n/a")

# ── Distribution ─────────────────────────────────────────────────────────────
st.divider()
st.subheader("Return distribution — fat tails made visible")
st.caption(
    "Crypto returns pile up in the center and the extremes versus a normal fit; "
    f"recent excess kurtosis {na(recent.excess_kurtosis)} (normal = 0)."
)
closes = [p.close for p in prices]
st.plotly_chart(charts.returns_histogram(closes[-(window + 1):]),
                config={"displayModeBar": False})

# ── Recent vs full table ─────────────────────────────────────────────────────
st.subheader(f"Recent {window}d vs full history ({len(closes)}d)")
rows = [
    ("Mean log return", recent.mean_return, full.mean_return, 5),
    ("Std deviation", recent.std_return, full.std_return, 5),
    ("Excess kurtosis (fat tails)", recent.excess_kurtosis, full.excess_kurtosis, 3),
    ("Return ACF lag 1", recent.acf_return_1, full.acf_return_1, 3),
    ("|Return| ACF lag 1", recent.acf_abs_1, full.acf_abs_1, 3),
    ("|Return| ACF lag 5", recent.acf_abs_5, full.acf_abs_5, 3),
    ("|Return| ACF lag 10", recent.acf_abs_10, full.acf_abs_10, 3),
    ("|Return| ACF lag 20", recent.acf_abs_20, full.acf_abs_20, 3),
    ("Volatility clustering", recent.volatility_clustering_score,
     full.volatility_clustering_score, 3),
    ("Hill tail — right (pumps)", recent.hill_right, full.hill_right, 3),
    ("Hill tail — left (crashes)", recent.hill_left, full.hill_left, 3),
]
st.dataframe(
    [
        {
            "Metric": label,
            f"Recent {window}d": na(rv, "{:." + str(dg) + "f}"),
            "Full history": na(fv, "{:." + str(dg) + "f}"),
        }
        for label, rv, fv, dg in rows
    ],
    hide_index=True,
    height=430,
)
skipped = sorted(set(recent.skipped_metrics) | set(full.skipped_metrics))
if skipped:
    st.caption(
        "n/a = window too short for the statistic — never substituted with a default. "
        f"Skipped: {', '.join(skipped)}"
    )

# ── Drift ────────────────────────────────────────────────────────────────────
st.divider()
st.subheader("Regime drift")
st.markdown(
    f"Distance between the two fingerprints: "
    f"<b style='color:{GOLD}'>{drift.distance:.4f}</b> — 0 means the recent window is "
    "statistically indistinguishable from history. This same distance function is the "
    "M2 realism score and the M3 GA fitness.",
    unsafe_allow_html=True,
)
if drift.contributions:
    st.plotly_chart(charts.drift_contributions(drift.contributions),
                    config={"displayModeBar": False})
if drift.skipped_metrics:
    st.caption(f"Excluded from the distance (insufficient data): {', '.join(drift.skipped_metrics)}")

zero_cost_footer()
