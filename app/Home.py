"""Home — a short landing: the newest day's verdict line and the three pages.

Reads stored rows only ($0). Plan 016 stage 1.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import streamlit as st

from app.components.ui import page_setup, trap_badge, verdict_badge, zero_cost_footer
from app.services import (
    active_population,
    DEFAULT_SYMBOL,
    crowd_days,
    get_crowd_runs,
    newest_run,
    verdict_line,
)

POPULATION = active_population()
page_setup("Home", "🧭")

st.title("KZAI Finance")
st.caption(
    "Thirty-six named people trade one market on paper, every day, with money they "
    "carry forward. This app shows what they did, what it cost them, and how the "
    "record scores against what the market actually did."
)

runs = get_crowd_runs(POPULATION, DEFAULT_SYMBOL)
latest = newest_run(runs)

if latest is None:
    st.info(
        f"No crowd run stored yet for **{DEFAULT_SYMBOL}** / population **{POPULATION}**. "
        "The daily pipeline (`scripts/daily_run.py`) writes the first one; this app never spends."
    )
else:
    st.markdown(
        f"### {latest.simulation_date} · {verdict_badge(latest.verdict)} · "
        f"trap side {trap_badge(latest.trap_side)}",
        unsafe_allow_html=True,
    )
    st.write(verdict_line(latest))
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Close", f"${latest.close:,.0f}")
    c2.metric("Net flow", f"${latest.net_flow_usd:,.0f}", f"{latest.flow_ratio * 100:+.2f}% of equity")
    c3.metric("Crowd equity", f"${latest.crowd_equity_usd:,.0f}")
    c4.metric("Stored days", f"{len(crowd_days(runs))}", f"{len(runs)} runs")

st.divider()
st.page_link("pages/1_Today.py", label="Today — one stored day in full: verdict, flows, the note, all 36 people", icon="📅")
st.page_link("pages/2_Record.py", label="Record — the crowd scored against real closes, with denominators", icon="🎯")
st.page_link("pages/3_People.py", label="People — who the 36 are, what they read, and their wallets now", icon="👥")

zero_cost_footer()
