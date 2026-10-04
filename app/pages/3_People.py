"""People — the roster, each person's card, who they know, what they said and believe, and their wallets now. $0."""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

import pandas as pd
import streamlit as st

from app.components.ui import md, mood_badge, na, page_setup, zero_cost_footer
from datetime import timedelta

from app.services import (
    RECENT_MESSAGE_DAYS,
    active_population,
    DEFAULT_SYMBOL,
    get_latest_beliefs,
    get_latest_persona_states,
    get_messages,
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

latest = get_latest_persona_states(POPULATION, DEFAULT_SYMBOL)
as_of = max((d.simulation_date for d in latest.values()), default=None)
# Plan 019 stage 7: current beliefs and the last week's words, both read-only and optional.
messages = get_messages(POPULATION, DEFAULT_SYMBOL, as_of - timedelta(days=RECENT_MESSAGE_DAYS), as_of) if as_of else []
rows = people_rows(personas, latest, get_latest_beliefs(POPULATION, DEFAULT_SYMBOL), messages)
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
            "sub-type": r["subtype"],
            "round": r["round"],
            "model": r["model"],
            "loss tol %": r["loss_tolerance_pct"],
            "patience d": r["patience_days"],
            "leverage": r["leverage"],
            "beliefs": len(r["beliefs"]),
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
        title = f"{r['code']}" + (f" · {r['subtype'].replace('_', ' ')}" if r["subtype"] else "") + f" · {r['model']}"
        with st.expander(title + (f" ({r['reasoning_effort']})" if r["reasoning_effort"] else "") + (" · round A" if r["round"] == "A" else "")):
            st.markdown(md(r["backstory"]))
            st.markdown(md(
                f"Loss tolerance {na(r['loss_tolerance_pct'], '{:.1f}%')} · patience {r['patience_days']} days · "
                f"leverage {na(r['leverage'], '{:.1f}x')} · started with ${r['initial_cash_usd']:,.0f} "
                f"({r['initial_btc_fraction']:.0%} in BTC)"
            ))
            st.write(f"Reads: {reads_summary(r['reads'])}")
            if r["follows"] or r["friends"] or r["groups"]:
                st.write(
                    "Follows " + (", ".join(r["follows"]) or "nobody")
                    + " · friends " + (", ".join(f"{k} ({v})" for k, v in r["friends"].items()) or "none")
                    + " · groups " + (", ".join(r["groups"]) or "none")
                )
            if r["tools"]:
                st.caption("Tools: " + ", ".join(f"{k} {v}" if not isinstance(v, dict) else f"{k} {v.get('per_day', '')}/day" for k, v in r["tools"].items()))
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
            # Plan 019 stage 6/7: what the person believes (their own words, from their own facts).
            if r["beliefs"]:
                st.markdown(f"**Beliefs** (reflection of {r['beliefs_as_of']})")
                for b in r["beliefs"]:
                    st.markdown(f"- {md(b['text'])}  \n  <small>from: {md(b['from_fact'])}</small>", unsafe_allow_html=True)
            else:
                st.caption("No beliefs yet: the first Sunday reflection writes them.")
            # Plan 019 stage 5/7: the last week's posts, DMs and group messages.
            if r["recent_messages"]:
                st.markdown("**Recently said**")
                for m in r["recent_messages"]:
                    to = f" → {m['to']}" if m["to"] else ""
                    st.markdown(f"- {m['date']} · {m['kind']}{to} ({m['round']}): {md(m['text'])}")

zero_cost_footer()
