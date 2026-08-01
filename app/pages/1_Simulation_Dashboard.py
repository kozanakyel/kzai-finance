"""Simulation Dashboard — the flagship page. Reads persisted rows only ($0).

One stored run, fully unpacked: population pressure, the six personalities,
herding, the market maker's incentive view, the game theorist's trap call, and
the probability-weighted scenarios. Every number comes from the run's persisted
payload — nothing is recomputed, nothing is invented.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

import streamlit as st

from ai.chains.engine_forecast_chain import ENGINE_FORECAST_VERSION
from ai.schemas.simulation.simulation_result import SimulationResult
from app.components import charts
from app.components.ui import (
    badge,
    bias_badge,
    emotion_badge,
    na,
    page_setup,
    zero_cost_footer,
)
from app.components.charts import ACTION_COLORS, BEAR, BULL, GOLD, NEUTRAL
from app.services import get_simulations, get_symbols

page_setup("Simulation Dashboard", "🧠")
st.title("Simulation Dashboard")

# ── Run selection ────────────────────────────────────────────────────────────
symbols = get_symbols()
symbol = st.sidebar.selectbox("Symbol", symbols, index=0)
runs = get_simulations(symbol)
if not runs:
    st.info(f"No simulation runs stored for **{symbol}** yet.")
    zero_cost_footer()
    st.stop()

# Newest first; same-day runs are distinct entries — the log is append-only.
ordered = sorted(runs, key=lambda r: (r.simulation_date, r.generated_at), reverse=True)
labels = [
    f"{r.simulation_date} · {r.final_short_term_bias} · {r.engine_version} "
    f"· run {str(r.run_id)[:8]}"
    for r in ordered
]
# Default to the newest LLM-chain run: this page is the full behavioral
# breakdown (personalities, MM, game theory), which a numeric-forecast row
# cannot render — defaulting to one opened the page on a degraded view.
default_index = next(
    (
        i
        for i, r in enumerate(ordered)
        if r.engine_version != ENGINE_FORECAST_VERSION
        and not r.engine_version.startswith("engine-numeric")
    ),
    0,
)
choice = st.sidebar.selectbox("Run", labels, index=default_index)
record = ordered[labels.index(choice)]

try:
    result = SimulationResult.model_validate(record.payload)
except Exception:
    st.error(
        "This run's stored payload does not validate against the current schema "
        f"(engine {record.engine_version}). Showing scalar columns only."
    )
    result = None

st.caption(
    f"{symbol} · {record.simulation_date} · engine {record.engine_version} · "
    f"generated {record.generated_at:%Y-%m-%d %H:%M} UTC · run {str(record.run_id)[:8]}"
)

# ── Verdict strip ────────────────────────────────────────────────────────────
v1, v2, v3, v4 = st.columns(4)
with v1:
    st.markdown("**Short-term**  \n" + bias_badge(record.final_short_term_bias),
                unsafe_allow_html=True)
with v2:
    st.markdown("**Medium-term**  \n" + bias_badge(record.final_medium_term_bias),
                unsafe_allow_html=True)
with v3:
    st.markdown("**Crowd emotion**  \n" + emotion_badge(record.dominant_emotion),
                unsafe_allow_html=True)
with v4:
    st.metric("Confidence", f"{record.final_confidence:.0%}")

# ── Population pressure ──────────────────────────────────────────────────────
st.divider()
st.subheader("Population pressure")
d_col, h_col = st.columns(2, gap="large")
with d_col:
    st.plotly_chart(
        charts.pressure_donut(
            record.total_buy_pressure,
            record.total_sell_pressure,
            record.total_hold_percentage,
        ),
        config={"displayModeBar": False},
    )
    flow = record.weighted_capital_flow
    arrow = "🟢 ↑ inflow" if flow > 0.05 else "🔴 ↓ outflow" if flow < -0.05 else "⚪ → flat"
    st.markdown(f"**Capital flow** {arrow} `{flow:+.3f}`")
with h_col:
    st.plotly_chart(
        charts.herding_gauge(record.herding_direction, record.herding_intensity),
        config={"displayModeBar": False},
    )
    st.caption(
        f"Headcount herding vs **capital-weighted** {na(record.capital_weighted_herding, '{:+.2f}')} — "
        "when the crowd leans one way and the capital leans the other, that split is "
        "exactly what a liquidity hunt feeds on."
    )

# ── Personalities ────────────────────────────────────────────────────────────
if result is not None and result.market_pressure.decisions:
    st.divider()
    st.subheader("The six personalities")
    decisions = result.market_pressure.decisions
    st.plotly_chart(charts.personality_impact_bars(decisions),
                    config={"displayModeBar": False})

    cols = st.columns(3)
    for i, d in enumerate(decisions):
        with cols[i % 3]:
            color = ACTION_COLORS.get(d.action.value, NEUTRAL)
            name = d.personality_type.value.replace("_", " ").title()
            fallback = " · ⚠️ fallback (LLM failed)" if d.is_fallback else ""
            with st.container(border=True):
                st.markdown(
                    f"**{name}** {badge(d.action.value, color)}{fallback}",
                    unsafe_allow_html=True,
                )
                st.progress(d.confidence, text=f"confidence {d.confidence:.0%}")
                st.caption(
                    f"impact {d.market_impact:.3f} · capital flow {d.capital_flow_score:+.2f} · "
                    f"{d.time_horizon.value} · risk {d.risk_level.value}"
                )
                if d.reasoning:
                    with st.expander("reasoning"):
                        st.write(d.reasoning)

# ── Market maker + game theorist ─────────────────────────────────────────────
if result is not None:
    st.divider()
    mm_col, gt_col = st.columns(2, gap="large")

    with mm_col:
        st.subheader("Market maker")
        mm = result.market_maker
        st.markdown(
            f"short-term {bias_badge(mm.short_term_bias)} · long-term {bias_badge(mm.long_term_bias)} · "
            + badge(f"crowded: {mm.crowded_side}", GOLD),
            unsafe_allow_html=True,
        )
        st.progress(mm.utility_score, text=f"model confidence {mm.utility_score:.0%}")
        if mm.preferred_strategy:
            st.markdown(f"**Strategy** — {mm.preferred_strategy}")
        if mm.liquidity_hunt_zone:
            st.markdown(f"**Liquidity hunt zone** — {mm.liquidity_hunt_zone}")
        if mm.risk_to_strategy:
            st.caption(f"Risk to this read: {mm.risk_to_strategy}")
        st.caption(mm.disclaimer)

    with gt_col:
        st.subheader("Game theorist")
        gt = result.game_theory
        trap_color = BEAR if gt.trap_probability >= 0.5 else GOLD if gt.trap_probability >= 0.25 else BULL
        st.markdown(
            badge(f"trap: {gt.trap_type.value}", trap_color)
            + f" · bias {bias_badge(gt.short_term_bias)} · "
            + badge(f"medium-term risk: {gt.medium_term_risk}", NEUTRAL),
            unsafe_allow_html=True,
        )
        st.progress(gt.trap_probability, text=f"trap probability {gt.trap_probability:.0%}")
        if gt.dominant_group:
            st.markdown(f"**Strategic advantage** — {gt.dominant_group}")
        if gt.payoff_summary:
            st.markdown(f"**Payoffs** — {gt.payoff_summary}")
        if gt.strategic_interpretation:
            with st.expander("full interpretation"):
                st.write(gt.strategic_interpretation)
        st.caption(gt.disclaimer)

# ── Scenarios ────────────────────────────────────────────────────────────────
if result is not None and result.scenarios.scenarios:
    st.divider()
    st.subheader("Scenarios")
    st.caption(
        f"Dominant: **{result.scenarios.dominant_scenario.value}** · "
        f"oracle confidence {result.scenarios.overall_confidence:.0%}"
    )
    st.plotly_chart(charts.scenario_bars(result.scenarios.scenarios),
                    config={"displayModeBar": False})
    for s in sorted(result.scenarios.scenarios, key=lambda x: -x.probability):
        with st.expander(
            f"{s.scenario_type.value.title()} — {s.probability:.0%}, "
            f"target {s.price_target_pct:+.1f}%"
        ):
            st.markdown(f"**Catalyst** — {s.key_catalyst}")
            st.write(s.narrative)
            st.caption(f"Invalidated if: {s.invalidation_condition}")

# ── The honest footer ────────────────────────────────────────────────────────
if result is not None:
    st.divider()
    if result.invalidation_condition:
        st.markdown(f"**This read is invalidated if:** {result.invalidation_condition}")
    if result.risk_warning:
        st.warning(result.risk_warning)
    if result.warnings:
        st.caption("Run warnings: " + " · ".join(result.warnings))

zero_cost_footer()
