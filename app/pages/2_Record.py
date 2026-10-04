"""Record — the stored crowd scored against real closes. Pure evaluator, $0."""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

import pandas as pd
import streamlit as st

from app.components import charts
from app.components.ui import credibility_caveat, md, na, page_setup, pct, rate, usd, zero_cost_footer
from app.services import (
    active_population,
    DEFAULT_SYMBOL,
    MIN_CREDIBLE_SAMPLE,
    crowd_record,
    equity_series,
    get_crowd_runs,
    get_population_days,
    get_prices,
    is_credible,
)

POPULATION = active_population()
page_setup("Record", "🎯")
st.title("Record")
st.caption("Every rate shows its denominator. Statistics that cannot be measured say n/a.")

report = crowd_record(POPULATION, DEFAULT_SYMBOL)
if report is None or report.n_runs == 0:
    st.info(f"No crowd runs stored yet for {DEFAULT_SYMBOL} / {POPULATION}.")
    zero_cost_footer()
    st.stop()

if not is_credible(report):
    credibility_caveat(report.n_days_scored, MIN_CREDIBLE_SAMPLE)

# ── Headline ─────────────────────────────────────────────────────────────────
h1, h2, h3, h4 = st.columns(4)
h1.metric("Days scored", f"{report.n_days_scored}", f"{report.n_runs} runs stored")
h2.metric("Last scored day", f"{report.last_day}" if report.last_day else "n/a", f"first {report.first_day}")
h3.metric("Crowd P&L (net of deposits)", pct(report.crowd_pnl_pct), f"buy-and-hold {pct(report.buy_and_hold_pct)}")
h4.metric("Market-maker P&L", usd(report.mm_pnl_usd), f"fees {usd(report.mm_fee_income_usd)}")
st.caption(md(
    f"Window {report.first_day} → {report.last_day} · "
    f"crowd equity {usd(report.crowd_start_equity_usd)} → {usd(report.crowd_end_equity_usd)} · "
    f"deposits {usd(report.crowd_deposits_usd)} (new cash, not gains) · asleep rows {report.n_asleep} · "
    f"modes {report.mode_counts} · est. model cost ${report.total_cost_usd:.4f}"
))

# ── Charts ───────────────────────────────────────────────────────────────────
series = equity_series(
    get_crowd_runs(POPULATION, DEFAULT_SYMBOL),
    get_population_days(POPULATION, DEFAULT_SYMBOL),
    get_prices(DEFAULT_SYMBOL),
)
st.subheader("Crowd equity vs buy-and-hold")
st.plotly_chart(
    charts.crowd_vs_buy_and_hold(series.dates, series.crowd_equity, series.buy_and_hold_equity),
    use_container_width=True,
    config={"displayModeBar": False},
)
st.caption(
    "Buy-and-hold is the crowd's starting equity left in BTC at the stored close. "
    "Latest run per day; marked to real closes."
)
st.subheader("Market-maker book equity")
st.plotly_chart(
    charts.market_maker_equity(series.dates, series.mm_equity),
    use_container_width=True,
    config={"displayModeBar": False},
)
with st.expander("Table view of both series"):
    st.dataframe(
        pd.DataFrame(
            {
                "day": series.dates,
                "close": series.closes,
                "crowd equity": series.crowd_equity,
                "buy-and-hold": series.buy_and_hold_equity,
                "mm equity": series.mm_equity,
                "mm fees": series.mm_fee_income,
            }
        ),
        hide_index=True,
        use_container_width=True,
    )

# ── Cohort P&L ───────────────────────────────────────────────────────────────
st.divider()
st.subheader("Cohort P&L vs buy-and-hold")
cohorts = pd.DataFrame([c.model_dump() for c in report.cohorts])
if not cohorts.empty:
    cohorts["vs buy-and-hold"] = (
        cohorts["pnl_pct"] - report.buy_and_hold_pct if report.buy_and_hold_pct is not None else None
    )
    st.dataframe(
        cohorts[
            ["archetype", "n_personas", "start_equity_usd", "end_equity_usd", "pnl_pct",
             "vs buy-and-hold", "n_buys", "n_sells", "n_holds", "n_fallback"]
        ],
        hide_index=True,
        use_container_width=True,
        column_config={
            "n_personas": st.column_config.NumberColumn("n"),
            "start_equity_usd": st.column_config.NumberColumn("start $", format="$%,.0f"),
            "end_equity_usd": st.column_config.NumberColumn("end $", format="$%,.0f"),
            "pnl_pct": st.column_config.NumberColumn("P&L %", format="%+.2f%%"),
            "vs buy-and-hold": st.column_config.NumberColumn("vs B&H, pts", format="%+.2f"),
            "n_buys": "buys", "n_sells": "sells", "n_holds": "holds", "n_fallback": "fallbacks",
        },
    )
    st.caption(f"Buy-and-hold over the same window: {pct(report.buy_and_hold_pct)}. Marked to real closes; P&L net of deposits.")
else:
    st.write("No persona rows scored.")

# Plan 019 stage 7: the same table by sub-type (folder-minted people only).
if report.subtype_cohorts:
    st.subheader("By sub-type")
    subs = pd.DataFrame([c.model_dump() for c in report.subtype_cohorts])
    subs["vs buy-and-hold"] = subs["pnl_pct"] - report.buy_and_hold_pct if report.buy_and_hold_pct is not None else None
    st.dataframe(
        subs[["archetype", "subtype", "n_personas", "start_equity_usd", "end_equity_usd", "deposits_usd", "pnl_pct",
              "vs buy-and-hold", "n_buys", "n_sells", "n_holds", "n_reflex_orders", "n_asleep", "n_fallback"]],
        hide_index=True,
        use_container_width=True,
        column_config={
            "n_personas": st.column_config.NumberColumn("n"),
            "start_equity_usd": st.column_config.NumberColumn("start $", format="$%,.0f"),
            "end_equity_usd": st.column_config.NumberColumn("end $", format="$%,.0f"),
            "deposits_usd": st.column_config.NumberColumn("deposits $", format="$%,.0f"),
            "pnl_pct": st.column_config.NumberColumn("P&L %", format="%+.2f%%"),
            "vs buy-and-hold": st.column_config.NumberColumn("vs B&H, pts", format="%+.2f"),
            "n_buys": "buys", "n_sells": "sells", "n_holds": "holds", "n_reflex_orders": "reflex fills",
            "n_asleep": "asleep", "n_fallback": "fallbacks",
        },
    )

# ── Correlations & verdict ───────────────────────────────────────────────────
st.divider()
c_col, v_col = st.columns(2, gap="large")
with c_col:
    st.subheader(f"Correlations (n={report.n_corr} days with a next close)")
    st.write(f"activity vs |next-day return|: **{na(report.corr_activity_absret, '{:+.3f}')}**")
    st.write(f"net flow vs next-day return: **{na(report.corr_flow_nextret, '{:+.3f}')}**")
    st.write(f"implied move vs real move: **{na(report.corr_implied_real, '{:+.3f}')}**")
    st.caption("Pearson r; n/a below 3 days or when a series does not vary.")
with v_col:
    st.subheader("Verdict (secondary, ±1% band, 1 day)")
    st.write(f"hit rate: **{rate(report.verdict_hit_rate, report.verdict_n)}**")
    st.write(f"always-neutral baseline: **{rate(report.neutral_baseline, report.verdict_n)}**")
    st.write(f"spread: {report.verdict_spread or 'n/a'}")
    st.caption("A hit rate at or below the neutral baseline is a base rate wearing a forecast's clothes.")

# ── Per model ────────────────────────────────────────────────────────────────
st.divider()
st.subheader("Per model")
models = pd.DataFrame([m.model_dump() for m in report.models])
if not models.empty:
    models["action_shares"] = models["action_shares"].map(
        lambda d: ", ".join(f"{k} {v:.0%}" for k, v in sorted(d.items()))
    )
    st.dataframe(
        models,
        hide_index=True,
        use_container_width=True,
        column_config={
            "n_decisions": "decisions", "n_fallback": "fallbacks",
            "action_shares": "action shares",
            "mean_latency_s": st.column_config.NumberColumn("mean latency s", format="%.2f"),
            "cost_usd": st.column_config.NumberColumn("cost $", format="$%.4f"),
        },
    )

zero_cost_footer()
