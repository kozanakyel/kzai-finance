"""Daily Newspaper — the paper the simulation agents read. Stored rows only ($0).

Plan 014: each day the cron creates one multi-source paper (6 searches, distilled
per theme) and every personality archetype reads only ITS sections of it before
deciding. This page shows exactly what they saw — which is the whole point: if a
verdict was driven by a headline, the headline must be as auditable as the
verdict. Browsing never triggers a search; papers are created only by the daily
cron or `main.py newspaper`.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

import streamlit as st

from app.components.ui import badge, page_setup, zero_cost_footer
from app.components.charts import BEAR, BULL, NEUTRAL
from app.services import get_newspapers, get_symbols

page_setup("Daily Newspaper", "🗞️")
st.title("Daily Newspaper")
st.caption(
    "The distilled multi-source paper the simulation's behavioral cohorts read — "
    "each archetype sees only its own sections. Reading here is $0; papers are "
    "created by the daily run, never by browsing."
)

THEME_LABELS: dict[str, str] = {
    "macro_economic": "Macro & Economy",
    "regulatory_political": "Regulation & Politics",
    "market_analysis": "Market Analysis",
    "geopolitical_global": "Geopolitics",
    "technical_trading": "Technicals & Trading",
    "social_pulse": "Social Pulse (X/Twitter)",
}

symbols = get_symbols()
symbol = st.sidebar.selectbox("Symbol", symbols, index=0)

papers = get_newspapers(symbol)
if not papers:
    st.info(
        f"No newspapers stored for **{symbol}** yet. The daily run creates one per "
        "day going forward (`scripts/daily_run.py`), or create today's by hand: "
        "`python main.py newspaper`."
    )
    zero_cost_footer()
    st.stop()

dates = [p.date for p in papers]
selected_date = st.sidebar.selectbox(
    "Edition", list(reversed(dates)), index=0, format_func=str
)
paper = next(p for p in papers if p.date == selected_date)

# ── Edition health strip ─────────────────────────────────────────────────────
c1, c2, c3, c4 = st.columns(4)
c1.metric("Edition", str(paper.date))
c2.metric("Sources", f"{paper.sources_ok}/{paper.sources_total}")
filled = sum(1 for v in paper.digest.values() if v is not None)
c3.metric("Themes filled", f"{filled}/{len(paper.digest)}")
with c4:
    if "distillation_failed" in paper.warnings:
        st.markdown("**Status**  \n" + badge("RAW ONLY", BEAR), unsafe_allow_html=True)
    elif paper.sources_ok < paper.sources_total:
        st.markdown("**Status**  \n" + badge("PARTIAL", NEUTRAL), unsafe_allow_html=True)
    else:
        st.markdown("**Status**  \n" + badge("COMPLETE", BULL), unsafe_allow_html=True)
st.caption(f"Generated {paper.generated_at:%Y-%m-%d %H:%M} UTC")

# ── Who reads what ───────────────────────────────────────────────────────────
# app → ai imports are allowed (roadmap layer rules); the section map is the
# same config the personality agents slice by, so this can never drift from it.
from ai.config.simulation_config import PERSONALITY_NEWSPAPER_SECTIONS  # noqa: E402

readers_by_theme: dict[str, list[str]] = {}
for ptype, sections in PERSONALITY_NEWSPAPER_SECTIONS.items():
    for theme in sections:
        readers_by_theme.setdefault(theme, []).append(
            ptype.value.replace("_", " ").title()
        )

# ── The paper ────────────────────────────────────────────────────────────────
st.divider()
for theme, label in THEME_LABELS.items():
    text = paper.digest.get(theme)
    readers = ", ".join(readers_by_theme.get(theme, [])) or "—"
    st.subheader(label)
    st.caption(f"Read by: {readers}")
    if text is None:
        st.markdown("*n/a — source failed or nothing usable (never invented)*")
    else:
        st.markdown(text)
    st.divider()

if paper.warnings:
    with st.expander(f"Warnings ({len(paper.warnings)})"):
        for w in paper.warnings:
            st.markdown(f"- `{w}`")

st.caption(
    "*A theme shown as n/a stayed null all the way into the agents' prompts — "
    "missing data is disclosed, never dressed up as a quiet news day. Full raw "
    "sources are stored in the row's payload for audit.*"
)
zero_cost_footer()
