"""Home — the latest verdict at a glance. Reads persisted rows only ($0)."""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import streamlit as st

from app.components import charts
from app.components.ui import (
    bias_badge,
    direction_badge,
    emotion_badge,
    na,
    page_setup,
    verdict_card,
    zero_cost_footer,
)
from ai.chains.engine_forecast_chain import ENGINE_FORECAST_VERSION
from ai.chains.financial_simulation_chain import SIMULATION_ENGINE_VERSION
from app.services import get_simulations, get_symbols, get_track_record

page_setup("Home", "🧭")

st.title("KZAI Finance")
st.caption(
    "Behavioral market simulation — who is positioned where, who gets trapped, "
    "and a track record honest enough to bet against."
)

symbols = get_symbols()
symbol = st.sidebar.selectbox("Symbol", symbols, index=0)

runs = get_simulations(symbol)
if not runs:
    st.info(
        f"No simulation runs stored for **{symbol}** yet. "
        "Run `python scripts/daily_run.py` (or the Run Simulation page) to create the first one."
    )
    zero_cost_footer()
    st.stop()

# The flagship card is pinned to the LLM simulation chain's engine version:
# without the pin, the first daily numeric-engine forecast (its own
# engine_version, tiny sample) would silently take over this page (plan 010 D6).
llm_runs = [r for r in runs if r.engine_version == SIMULATION_ENGINE_VERSION]
engine_runs = [r for r in runs if r.engine_version == ENGINE_FORECAST_VERSION]
latest = (llm_runs or runs)[-1]
if not llm_runs:
    # An engine-version bump resets this filter to empty until the next daily
    # run lands. Falling back is fine — doing it silently is not (plan 012).
    st.warning(
        f"No runs stored yet for the current engine version "
        f"`{SIMULATION_ENGINE_VERSION}` — showing the most recent run from "
        f"`{latest.engine_version}` instead. The next daily run starts the new "
        f"version's record."
    )

# ── Verdict ──────────────────────────────────────────────────────────────────
left, right = st.columns([3, 2], gap="large")
with left:
    verdict_card(
        latest.final_short_term_bias,
        latest.final_confidence,
        f"{symbol} · {latest.simulation_date} · short-term",
    )
    ml_call = (
        direction_badge(latest.ml_prediction)
        if latest.ml_prediction is not None
        else "<b>no call</b>"
    )
    st.markdown(
        f"medium-term {bias_badge(latest.final_medium_term_bias)} · "
        f"crowd emotion {emotion_badge(latest.dominant_emotion)} · "
        f"XGBoost says {ml_call}",
        unsafe_allow_html=True,
    )
    sim_dir = {"bullish": "UP", "bearish": "DOWN", "neutral": "NEUTRAL"}[
        latest.final_short_term_bias.lower()
    ]
    if latest.ml_prediction is None:
        st.caption(
            "This run stored no XGBoost prediction, so there is nothing to "
            "compare against today."
        )
    elif sim_dir == latest.ml_prediction.upper():
        st.caption("Simulation and the ML baseline **agree** today.")
    else:
        st.caption(
            "Simulation and the ML baseline **disagree** today — "
            "the Track Record page shows who has been right."
        )
    if engine_runs:
        eng = engine_runs[-1]
        agree = eng.final_short_term_bias == latest.final_short_term_bias
        st.caption(
            f"Numeric engine (M3) · {eng.simulation_date} "
            f"{bias_badge(eng.final_short_term_bias)} at {eng.final_confidence:.0%} "
            f"replication agreement — "
            f"{'**agrees** with' if agree else '**differs** from'} the LLM verdict.",
            unsafe_allow_html=True,
        )

with right:
    st.plotly_chart(
        charts.herding_gauge(latest.herding_direction, latest.herding_intensity),
        config={"displayModeBar": False},
    )
    st.caption("Herding (headcount): −1 all sellers · +1 all buyers")

# ── Quick stats ──────────────────────────────────────────────────────────────
st.divider()
c1, c2, c3, c4, c5 = st.columns(5)
c1.metric("Latest price", f"${latest.latest_price:,.0f}")
c2.metric("Buy pressure", f"{latest.total_buy_pressure:.0%}")
c3.metric("Sell pressure", f"{latest.total_sell_pressure:.0%}")
c4.metric("Capital flow", f"{latest.weighted_capital_flow:+.3f}")
c5.metric("Capital herding", na(latest.capital_weighted_herding, "{:+.2f}"))

report = get_track_record(symbol, engine_version=SIMULATION_ENGINE_VERSION)
st.divider()
t1, t2, t3 = st.columns(3)
t1.metric("Stored runs", f"{len(llm_runs) or len(runs)}")
t2.metric("Scored days", f"{report.n_evaluated if report else 0}")
t3.metric(
    "Hit rate",
    "n/a" if report is None or report.hit_rate is None else f"{report.hit_rate:.0%}",
    help="See the Track Record page for baselines, exclusions, and the sample-size caveat — "
    "a hit rate without them is marketing.",
)
if report is not None and not report.is_statistically_credible:
    st.caption(
        f"⚠️ Sample below the credibility floor — treat the hit rate as plumbing, not proof. "
        f"Engine: {latest.engine_version} · generated {latest.generated_at:%Y-%m-%d %H:%M} UTC"
    )

st.page_link("pages/1_Simulation_Dashboard.py", label="→ Full simulation breakdown", icon="🧠")
st.page_link("pages/2_Track_Record.py", label="→ Track record vs baselines", icon="🎯")

zero_cost_footer()
