"""Run Simulation — the ONLY page that can spend LLM money.

Today only, by design. Backdating is refused because the news agent sends just
``{target_date, asset}`` to Perplexity with no published-before filter — research
for a past date returns articles written *after* it, and that hindsight would
leak into sentiment and inflate the very hit rate the Track Record page exists
to keep honest. Forward-scored days are the only kind that count.
"""
from __future__ import annotations

import argparse
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

import streamlit as st

from app.components.ui import page_setup
from app.services import _run_with_fresh_store, clear_caches, get_simulations, get_symbols
from core.config.settings import settings

page_setup("Run Simulation", "▶️", wide=False)
st.title("Run Simulation")

EST_LLM_CALLS = 11   # 9 simulation + 1 news + 1 sentiment (older days are DB-cached)
EST_COST_USD = 0.035

today = date.today()
known = get_symbols()
symbol = st.selectbox(
    "Symbol", sorted(set(known + [settings.default_symbol])),
    help="Binance-style symbol, e.g. BTCUSDT",
)
custom = st.text_input("…or a different symbol", placeholder="ETHUSDT")
if custom.strip():
    symbol = custom.strip().upper()

st.markdown(f"**Date: {today}** (today)")
st.caption(
    "Why no date picker: past-date news research has no published-before filter, so it "
    "would see articles written after the fact — hindsight the track record must not "
    "contain. The append-only log scores days forward only."
)

# ── Cost + duplicate warnings before any money moves ─────────────────────────
todays_runs = [r for r in get_simulations(symbol) if r.simulation_date == today]
st.info(
    f"This run makes **~{EST_LLM_CALLS} mini-class LLM calls ≈ ${EST_COST_USD:.3f}** "
    "(scenario + 6 personalities + market maker + game theorist, plus today's news and "
    "sentiment; earlier days come from the DB cache)."
)
if todays_runs:
    st.warning(
        f"**{symbol} already has {len(todays_runs)} run(s) stored for {today}.** "
        "The log is append-only: running again spends money and adds another row — it "
        "never overwrites. The Track Record scores the latest run of the day."
    )

confirmed = st.checkbox(f"I understand this spends ≈ ${EST_COST_USD:.3f} of LLM credit")
run_clicked = st.button("Run simulation", type="primary", disabled=not confirmed)

if run_clicked:
    args = argparse.Namespace(
        symbol=symbol, date=today, lookback_days=settings.report_default_lookback_days
    )

    with st.status(f"Running {symbol} · {today} — 30–90s…", expanded=True) as status:
        st.write("Price → news → sentiment → XGBoost → scenario → 6 personalities → "
                 "population math → market maker → game theorist → persist")
        try:
            from main import handle_simulation_command

            async def _work(store):
                # Same code path as the CLI and daily_run.py — one pipeline, three doors.
                await handle_simulation_command(args, store=store)
                return await store.fetch_simulations(symbol, today, today)

            rows = _run_with_fresh_store(_work)
        except Exception as exc:  # noqa: BLE001 — surface, don't crash the app
            status.update(label="Run failed", state="error")
            st.error(f"Simulation failed before persisting: {exc!r}")
            st.stop()

        if len(rows) <= len(todays_runs):
            # The chain never raises on a failed write — it warns and returns None.
            status.update(label="Ran, but nothing was persisted", state="error")
            st.error(
                "The chain completed but no new row landed in `simulation_runs` — "
                "check logs/app.log for `simulation_persist_failed`."
            )
            st.stop()

        newest = max(rows, key=lambda r: r.generated_at)
        status.update(label="Done — run persisted", state="complete")

    clear_caches()
    st.success(
        f"**{newest.final_short_term_bias.upper()}** · confidence "
        f"{newest.final_confidence:.0%} · run `{str(newest.run_id)[:8]}` appended to the log."
    )
    st.page_link("pages/1_Simulation_Dashboard.py",
                 label="→ See the full breakdown", icon="🧠")

st.divider()
st.caption(
    "Prefer hands-free? `python scripts/daily_run.py --skip-if-exists` on a daily "
    "schedule grows the track record without this page. Not financial advice."
)
