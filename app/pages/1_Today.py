"""Today — one stored crowd day in full. Mirrors `main.py crowd-day`. $0."""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

import pandas as pd
import streamlit as st

from app.components import charts
from app.components.ui import (
    action_badge,
    md,
    mood_badge,
    na,
    page_setup,
    trap_badge,
    verdict_card,
    zero_cost_footer,
)
from app.services import (
    active_population,
    DEFAULT_SYMBOL,
    NARRATIVE_SECTIONS,
    belief_line,
    crowd_day,
    crowd_days,
    get_crowd_runs,
    messages_view,
    payoff_rows,
    persona_rows,
)

POPULATION = active_population()
page_setup("Today", "📅")
st.title("Today")
st.caption("One stored day: what the crowd did, what the book absorbed, what the note said.")

runs = get_crowd_runs(POPULATION, DEFAULT_SYMBOL)
days = crowd_days(runs)
if not days:
    st.info(f"No crowd run stored yet for {DEFAULT_SYMBOL} / {POPULATION}.")
    zero_cost_footer()
    st.stop()

day = st.sidebar.selectbox("Day", days, index=0, format_func=lambda d: d.isoformat())
st.sidebar.caption(f"{DEFAULT_SYMBOL} · population {POPULATION} · {len(days)} stored days")

view = crowd_day(POPULATION, DEFAULT_SYMBOL, day)
if view is None:
    st.error(f"No run found for {day}.")
    st.stop()
run = view.run
if view.n_runs_stored > 1:
    st.caption(f"{view.n_runs_stored} runs stored for this day — the newest is shown (append-only rule).")

# ── Verdict, flows, heads, herding ───────────────────────────────────────────
left, right = st.columns([3, 2], gap="large")
with left:
    verdict_card(
        run.verdict, run.verdict_margin,
        f"{run.symbol} · {run.simulation_date} · {run.mode} · close ${run.close:,.0f}",
    )
    st.markdown(f"trap side {trap_badge(run.trap_side)}", unsafe_allow_html=True)
    f1, f2, f3, f4 = st.columns(4)
    f1.metric("Net flow", f"${run.net_flow_usd:,.0f}", f"{run.flow_ratio * 100:+.2f}% of equity")
    f2.metric("Gross flow", f"${run.gross_flow_usd:,.0f}", f"activity {run.activity_ratio * 100:.2f}%")
    f3.metric("Heads buy / sell / hold", f"{run.heads_buy} / {run.heads_sell} / {run.heads_hold}",
              f"{run.heads_asleep} asleep" if run.heads_asleep else None)
    f4.metric("Crowd equity", f"${run.crowd_equity_usd:,.0f}",
              f"deposits ${run.deposits_usd:,.0f}" if run.deposits_usd else None)
    st.caption(md(
        f"Implied move {na(run.crowd_implied_move_pct, '{:+.2f}%')} · "
        f"calls {run.n_called}/{run.n_personas}, fallbacks {run.n_fallback}, reflex fills {run.n_reflex_orders} · "
        f"cost ${run.cost_usd:.4f}"
    ))
    # Plan 019 stage 3: what the awake people thought, beside what their money did.
    believed = belief_line(run)
    if believed:
        st.caption(md(believed + " — reported beside the verdict, never counted in it"))
    # Plan 019 stage 0: how much of today a fixed rule table reproduces, and who could trade.
    st.caption(md(view.audit.summary() if view.audit else "rule check not computed for this run"))
with right:
    st.plotly_chart(
        charts.herding_gauge(run.headcount_herding, run.capital_herding),
        config={"displayModeBar": False},
    )
    st.caption("Headcount herding: −1 all sellers · +1 all buyers")

if run.warnings:
    for w in run.warnings:
        st.warning(w)

# ── Inputs the crowd saw ─────────────────────────────────────────────────────
m, s = view.market, view.sentiment
with st.expander("What the crowd was shown (market, sentiment, paper sections)"):
    st.write(
        f"Close {m.get('close')} · 24h {m.get('price_change_24h_pct')}% · 7d {m.get('price_change_7d_pct')}% · "
        f"RSI {m.get('rsi')} · vol {m.get('volatility')}% ({m.get('vol_regime')})"
    )
    st.write(
        f"Sentiment overall {s.get('overall')} · trader {s.get('trader')} · bitcoin {s.get('bitcoin')} · "
        f"fed {s.get('fed')} · politics {s.get('politics')}"
    )
    st.write("Paper sections present: " + (", ".join(view.sections_present) or "none"))

# ── Market maker & payoff matrix ─────────────────────────────────────────────
st.divider()
mm_col, pay_col = st.columns([2, 3], gap="large")
with mm_col:
    st.subheader("Market-maker book")
    mm = run.market_maker
    st.metric("Inventory", f"{mm.inventory_btc:+.4f} BTC")
    st.metric("Cash", f"${mm.cash_usd:,.0f}")
    st.metric("Equity", f"${mm.equity_usd:,.0f}", f"fees ${mm.fee_income_usd:,.0f}")
    st.caption("The computed liquidity provider takes the other side of net crowd flow.")
with pay_col:
    st.subheader("Payoff matrix")
    st.markdown(f"Trap side {trap_badge(run.trap_side)}", unsafe_allow_html=True)
    rows = payoff_rows(run)
    if rows:
        st.dataframe(
            pd.DataFrame(rows),
            hide_index=True,
            use_container_width=True,
            column_config={
                "shock_pct": st.column_config.NumberColumn("shock", format="%+.0f%%"),
                "forced_sell_usd": st.column_config.NumberColumn("forced sell $", format="$%,.0f"),
                "n_forced_sellers": st.column_config.NumberColumn("sellers"),
                "forced_buy_usd": st.column_config.NumberColumn("forced buy $", format="$%,.0f"),
                "n_forced_buyers": st.column_config.NumberColumn("buyers"),
            },
        )
        st.caption("What the crowd's own loss-tolerance and chase rules would force at each price shock.")
    else:
        st.write("No payoff matrix stored for this run.")

# ── Analyst note ─────────────────────────────────────────────────────────────
st.divider()
st.subheader("Analyst note")
nar = view.narrative
if view.has_note:
    st.caption(f"written by {nar.get('model', 'unknown model')}")
    for label, key in NARRATIVE_SECTIONS:
        text = nar.get(key, "")
        if text:
            st.markdown(f"**{label}.** {md(text)}")
    if nar.get("watch_tomorrow"):
        st.markdown("**Watch tomorrow**")
        for cond in nar["watch_tomorrow"]:
            st.markdown(f"- {md(cond)}")
    if nar.get("disclaimer"):
        st.caption(nar["disclaimer"])
elif nar:
    st.write(f"Note unavailable for this day: {nar.get('fallback_reason', 'model call failed')}.")
else:
    st.write("No note stored for this day (notes are written by runs after 2026-09-17).")

# ── The people ───────────────────────────────────────────────────────────────
st.divider()
people = persona_rows(view.persona_days, view.audit)
st.subheader(f"The people ({len(people)})")

filt_col, sort_col = st.columns([3, 2])
actions = filt_col.multiselect("Action", ["BUY", "SELL", "HOLD"], default=["BUY", "SELL", "HOLD"])
sort_by = sort_col.selectbox("Sort by", ["archetype", "order_usd", "equity_usd", "pnl_pct", "model"], index=0)
shown = [r for r in people if r["action"] in actions]
shown.sort(key=lambda r: (r[sort_by] is None, r[sort_by] if r[sort_by] is not None else 0),
           reverse=sort_by in ("order_usd", "equity_usd", "pnl_pct"))

table = pd.DataFrame(shown)[
    ["code", "model", "action", "order_source", "round", "trigger", "rule_trigger", "rule_match", "order_usd",
     "equity_usd", "pnl_pct", "mood", "fallback"]
] if shown else pd.DataFrame()
st.dataframe(
    table,
    hide_index=True,
    use_container_width=True,
    column_config={
        "order_usd": st.column_config.NumberColumn("order $", format="$%,.0f"),
        "equity_usd": st.column_config.NumberColumn("equity $", format="$%,.0f"),
        "pnl_pct": st.column_config.NumberColumn("P&L %", format="%+.1f%%"),
        "rule_trigger": st.column_config.TextColumn("rule table says"),
        "rule_match": st.column_config.CheckboxColumn("same as rule"),
        "order_source": st.column_config.TextColumn("source"),
    },
)
st.caption(
    "source: decision (the person was asked) · reflex / schedule (a standing order filled, no call) · "
    "asleep (did not look today, no call). round A people decide before round B reads them. "
    "P&L % is unrealized on the open position; it is n/a for people holding nothing. "
    "\"rule table says\" is the fixed checklist's answer on the same input (a / b when reading "
    "the paper could change it); empty when no audit was computed for this run."
)

# Plan 019 stage 5: the day's words. Words never move money.
said = messages_view(view.messages)
with st.expander(f"What they said — {len(said)} posts, DMs and group messages"):
    if not said:
        st.write("No messages stored for this day (talking starts with the btc-v2 population).")
    for m in said:
        to = f" → {m['to']}" if m["to"] else ""
        st.markdown(f"**{m['from']}**{to} · {m['kind']} · round {m['round']}: {md(m['text'])}")

with st.expander("Journals — what each person wrote today"):
    for r in shown:
        st.markdown(
            f"**{r['code']}** · {r['model']} · {action_badge(r['action'])} · "
            f"{mood_badge(r['mood'])} · trigger *{r['trigger']}*"
            + (" · fallback" if r["fallback"] else ""),
            unsafe_allow_html=True,
        )
        st.markdown(md(r["journal"]) or ("(no journal — " + (r["fallback_reason"] or "empty") + ")"))

zero_cost_footer()
