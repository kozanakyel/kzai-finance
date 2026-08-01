"""Weekly report — the digest live ($0) + one-click expert review (plan 013).

Browsing is $0: the digest is pure counting over cached rows, and previously
generated weekly Markdown reports render inline. The single confirm-gated
button is the only paid action — one narrative LLM call (~$0.01/week).
"""
from __future__ import annotations

import sys
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

import streamlit as st

from ai.chains.weekly_report_chain import render_weekly_markdown
from ai.ml.track_record import evaluate_track_record
from ai.ml.weekly_digest import build_weekly_digest
from app.services import _run_with_fresh_store, get_prices, get_simulations, get_symbols

st.set_page_config(page_title="Weekly Report", page_icon="🗓️", layout="wide")
st.title("🗓️ Weekly Report")
st.caption(
    "The weekly operating cadence: daily runs collect data, this page scores the "
    "closed week — short-term calls day by day, medium-term calls at 7 days "
    "(pending until they resolve), and the expert review that names the misses."
)

OUTPUT_ROOT = Path("outputs/weekly")

# ── Controls ─────────────────────────────────────────────────────────────────
symbols = get_symbols()
if not symbols:
    st.warning("No simulation runs stored yet — run the daily pipeline first.")
    st.stop()

col1, col2 = st.columns(2)
with col1:
    symbol = st.selectbox("Symbol", symbols)
with col2:
    week_ending = st.date_input(
        "Week ending",
        value=date.today() - timedelta(days=1),
        help="Last day of the 7-day window. Defaults to yesterday so every "
        "next-day move in the window has had a chance to realize.",
    )

simulations = get_simulations(symbol)
prices = get_prices(symbol)
digest = build_weekly_digest(simulations, prices, week_ending=week_ending)

if not digest.days:
    st.info(
        f"No stored runs in {digest.week_start} → {digest.week_end}. "
        "Pick a week that has data."
    )
    st.stop()

# ── The digest, live ($0) ────────────────────────────────────────────────────
m1, m2, m3, m4 = st.columns(4)
m1.metric("Week", f"{digest.week_start:%b %d} – {digest.week_end:%b %d}")
m2.metric(
    "Week move",
    f"{digest.week_pct:+.2f}%" if digest.week_pct is not None else "pending",
    digest.week_realized or None,
)
m3.metric(
    "Days with runs", f"{len(digest.days)} / 7",
    f"-{digest.n_missed_days} missed" if digest.n_missed_days else None,
)
short = digest.short_report
m4.metric(
    "Short-term this week",
    f"{short.hit_rate:.0%} ({short.n_evaluated}d)"
    if short and short.n_evaluated
    else "pending",
    help="Baselines, exclusions and the sample caveat are in the report below — "
    "a bare hit rate is the black box this product replaces.",
)
st.caption(f"Engine scored: `{digest.engine_version or 'n/a'}`")

st.dataframe(
    [
        {
            "date": str(r.simulation_date),
            "short bias": r.short_bias,
            "medium bias": r.medium_bias,
            "conf": f"{r.confidence:.0%}",
            "next-day": (
                f"{r.next_day_pct:+.2f}% ({r.next_day_realized})"
                if r.next_day_pct is not None
                else "pending"
            ),
            "hit": "—" if r.short_hit is None else ("✓" if r.short_hit else "✗"),
        }
        for r in digest.days
    ],
    hide_index=True,
    width="stretch",
)

# ── Generate ($ gate) ────────────────────────────────────────────────────────
st.divider()
st.subheader("Generate the weekly report")
st.info(
    "Generating spends **1 narrative LLM call** (≈ \\$0.01/week): a "
    "financial-expert review that names the week's hits and misses and frames "
    "next week as the stored scenarios. Every figure comes from the digest at \\$0."
)
confirmed = st.checkbox("I understand this spends LLM credit")

if st.button("Generate weekly report", type="primary", disabled=not confirmed):
    from ai.chains.weekly_report_chain import generate_weekly_review

    with st.status("Digest → weekly review → Markdown…", expanded=False) as status:
        try:
            cumulative = evaluate_track_record(
                simulations, prices, engine_version=digest.engine_version
            )
        except Exception:
            cumulative = None
        facts, review = _run_with_fresh_store(
            lambda store: generate_weekly_review(
                store, digest, simulations, cumulative=cumulative
            )
        )
        markdown = render_weekly_markdown(digest, review, facts)
        md_path = OUTPUT_ROOT / symbol / f"week_{digest.week_end}.md"
        md_path.parent.mkdir(parents=True, exist_ok=True)
        md_path.write_text(markdown, encoding="utf-8")

        pdf_path = None
        try:
            from infra.reporting.weekly_pdf_renderer import WeeklyPdfRenderer

            pdf_path = WeeklyPdfRenderer().write_weekly(
                digest, review, md_path.parent, facts=facts
            )
        except Exception:
            pass  # markdown already on disk — the PDF is a bonus, not a gate
        status.update(label=f"Report written to {md_path}", state="complete")

    if review.fallback:
        st.warning("Narrative service unavailable — deterministic template prose was used.")
    st.markdown(markdown)
    d1, d2 = st.columns(2)
    if pdf_path is not None and pdf_path.exists():
        d1.download_button(
            "⬇️ Download PDF",
            data=pdf_path.read_bytes(),
            file_name=pdf_path.name,
            mime="application/pdf",
            type="primary",
        )
    else:
        d1.warning("PDF rendering failed — the Markdown below is complete.")
    d2.download_button(
        "⬇️ Download Markdown",
        data=markdown.encode("utf-8"),
        file_name=md_path.name,
        mime="text/markdown",
    )

# ── Existing reports ($0 browsing) ───────────────────────────────────────────
st.divider()
st.subheader("Previously generated weekly reports")

existing = sorted(OUTPUT_ROOT.glob("*/week_*.md"), reverse=True)
if not existing:
    st.caption("None yet — generate the first one above.")
else:
    for md_file in existing[:12]:
        label = f"{md_file.parent.name} · {md_file.stem.replace('week_', 'week ending ')}"
        with st.expander(label):
            st.markdown(md_file.read_text(encoding="utf-8"))
            b1, b2 = st.columns(2)
            pdf_file = md_file.with_suffix(".pdf")
            if pdf_file.exists():
                b1.download_button(
                    "⬇️ Download PDF",
                    data=pdf_file.read_bytes(),
                    file_name=pdf_file.name,
                    mime="application/pdf",
                    key=f"pdf:{pdf_file}",
                )
            b2.download_button(
                "⬇️ Download Markdown",
                data=md_file.read_bytes(),
                file_name=md_file.name,
                mime="text/markdown",
                key=str(md_file),
            )

st.caption(
    "Weekly reports are research artifacts scored from the append-only run log. "
    "Every accuracy number carries its baselines, denominator, and exclusions. "
    "For informational purposes only. Not financial advice."
)
