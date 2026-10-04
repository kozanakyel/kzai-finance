"""People — the 36 personas, their reading map, and their wallets now. $0."""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

import pandas as pd
import streamlit as st

from app.components.ui import md, mood_badge, na, page_setup, zero_cost_footer
from app.services import (
    active_population,
    DEFAULT_SYMBOL,
    get_latest_persona_states,
    get_personas,
    people_rows,
    reads_summary,
)

POPULATION = active_population()
page_setup("People", "👥")
st.title("People")
st.caption("Generated once, stored, reused every day. Wallets are the newest stored state.")

personas = get_personas(POPULATION)
if not personas:
    st.info(f"No personas stored for population {POPULATION}.")
    zero_cost_footer()
    st.stop()

rows = people_rows(personas, get_latest_persona_states(POPULATION, DEFAULT_SYMBOL))
as_of = max((r["as_of"] for r in rows if r["as_of"]), default=None)
st.sidebar.caption(
    f"{len(rows)} people · population {POPULATION} · wallets as of {as_of or 'n/a'}"
)

archetypes = sorted({r["archetype"] for r in rows})
chosen = st.sidebar.multiselect("Archetype", archetypes, default=archetypes)
shown = [r for r in rows if r["archetype"] in chosen]

# ── Roster table ─────────────────────────────────────────────────────────────
table = pd.DataFrame(
    [
        {
            "code": r["code"],
            "archetype": r["archetype"],
            "model": r["model"],
            "loss tol %": r["loss_tolerance_pct"],
            "patience d": r["patience_days"],
            "leverage": r["leverage"],
            "whale alert": r["sees_whale_alert"],
            "retail chatter": r["sees_retail_chatter"],
            "equity $": r["equity_usd"],
            "P&L %": r["pnl_pct"],
            "mood": r["mood"],
        }
        for r in shown
    ]
)
st.dataframe(
    table,
    hide_index=True,
    use_container_width=True,
    column_config={
        "equity $": st.column_config.NumberColumn(format="$%,.0f"),
        "P&L %": st.column_config.NumberColumn(format="%+.1f%%"),
    },
)
st.caption("P&L % is unrealized on the open position; n/a means the person holds nothing or has not traded yet.")

# ── One card per person ──────────────────────────────────────────────────────
st.divider()
for arch in [a for a in archetypes if a in chosen]:
    st.subheader(arch)
    for r in [x for x in shown if x["archetype"] == arch]:
        with st.expander(f"{r['code']} · {r['model']}" + (f" ({r['reasoning_effort']})" if r["reasoning_effort"] else "")):
            st.markdown(md(r["backstory"]))
            st.markdown(md(
                f"Loss tolerance {na(r['loss_tolerance_pct'], '{:.1f}%')} · patience {r['patience_days']} days · "
                f"leverage {na(r['leverage'], '{:.1f}x')} · started with ${r['initial_cash_usd']:,.0f} "
                f"({r['initial_btc_fraction']:.0%} in BTC)"
            ))
            st.write(
                f"Reads: {reads_summary(r['reads'])} · whale alert {'yes' if r['sees_whale_alert'] else 'no'} · "
                f"retail chatter {'yes' if r['sees_retail_chatter'] else 'no'}"
            )
            if r["as_of"] is None:
                st.write("No stored day yet for this person.")
            else:
                w1, w2, w3, w4 = st.columns(4)
                w1.metric("Equity", f"${r['equity_usd']:,.0f}", f"realized ${r['realized_pnl_usd']:,.0f}")
                w2.metric("Cash", f"${r['cash_usd']:,.0f}")
                w3.metric("BTC", f"{r['btc_units']:.4f}", f"{r['days_in_position']} days in position")
                w4.metric("Unrealized P&L", na(r["pnl_pct"], "{:+.1f}%"))
                st.markdown(
                    f"mood {mood_badge(r['mood'])} · last actions {', '.join(r['last_actions']) or 'none'} · as of {r['as_of']}",
                    unsafe_allow_html=True,
                )
                if r["last_journal"]:
                    st.markdown(f"> {md(r['last_journal'])}")

zero_cost_footer()
