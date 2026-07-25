"""Customer behavioral report — one-click daily PDF in EN/TR/DE (plan 011).

Browsing this page is $0: it lists PDFs already generated under
``outputs/customer_reports``. The single confirm-gated button is the only paid
action — one narrative LLM call (~$0.005), plus one translation call for tr/de.
No engine, no simulation: everything else is read from persisted DB rows.
"""
from __future__ import annotations

import json
from pathlib import Path

import streamlit as st

from app.services import _run_with_fresh_store, get_symbols

st.set_page_config(page_title="Customer Report", page_icon="📄", layout="wide")
st.title("📄 Customer Behavioral Report")
st.caption(
    "Institutional-style daily PDF assembled entirely from stored runs — the LLM "
    "simulation verdict, market-maker & game-theory tables, the numeric engine's "
    "replication verdict, GA calibration status, and the honest track record."
)

OUTPUT_ROOT = Path("outputs/customer_reports")
LANGUAGES = {"en": "English", "tr": "Türkçe", "de": "Deutsch"}

# ── Controls ─────────────────────────────────────────────────────────────────
symbols = get_symbols()
if not symbols:
    st.warning("No simulation runs stored yet — run the daily pipeline first.")
    st.stop()

col1, col2 = st.columns(2)
with col1:
    symbol = st.selectbox("Symbol", symbols)
with col2:
    language = st.selectbox(
        "Language", list(LANGUAGES), format_func=lambda code: f"{LANGUAGES[code]} ({code})"
    )

extra = " + 1 translation call" if language != "en" else ""
st.info(
    f"Generating spends **1 narrative LLM call{extra}** (≈ $0.005–0.01). "
    "All figures come from the database at $0 — the LLM only writes the prose. "
    "If translation fails, the report ships in English and says so."
)
confirmed = st.checkbox("I understand this spends LLM credit")

if st.button("Generate report", type="primary", disabled=not confirmed):
    from ai.chains.customer_report_chain import generate_customer_report

    with st.status("DB bundle → narrative → charts → PDF…", expanded=False) as status:
        artifacts = _run_with_fresh_store(
            lambda store: generate_customer_report(store, symbol, language)
        )
        status.update(label="Report generated", state="complete")

    if artifacts.language != language:
        st.warning("Requested language unavailable (translation failed) — shipped English.")
    if artifacts.narrative_fallback:
        st.warning("Narrative service unavailable — deterministic template prose was used.")

    st.success(
        f"**{artifacts.symbol}** · {artifacts.report_date.isoformat()} · "
        f"{LANGUAGES.get(artifacts.language, artifacts.language)} · "
        f"{artifacts.llm_calls} LLM call(s) · {len(artifacts.chart_paths)} charts"
    )
    pdf_bytes = Path(artifacts.pdf_path).read_bytes()
    st.download_button(
        "⬇️ Download PDF",
        data=pdf_bytes,
        file_name=Path(artifacts.pdf_path).name,
        mime="application/pdf",
        type="primary",
    )

# ── Existing reports ($0 browsing) ───────────────────────────────────────────
st.divider()
st.subheader("Previously generated reports")

manifests = sorted(OUTPUT_ROOT.glob("*/*/manifest_*.json"), reverse=True)
if not manifests:
    st.caption("None yet — generate the first one above.")
else:
    for manifest_path in manifests[:30]:
        try:
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        except Exception:
            continue
        pdf_path = Path(manifest.get("pdf", ""))
        if not pdf_path.exists():
            continue
        label = (
            f"{manifest.get('symbol', '?')} · {manifest.get('report_date', '?')} · "
            f"{manifest.get('language', '?')}"
            + (" · fallback prose" if manifest.get("narrative_fallback") else "")
        )
        cols = st.columns([4, 1])
        cols[0].write(label)
        cols[1].download_button(
            "PDF",
            data=pdf_path.read_bytes(),
            file_name=pdf_path.name,
            mime="application/pdf",
            key=str(manifest_path),
        )

st.caption(
    "Reports are research artifacts generated from the append-only run log. "
    "Every accuracy number inside carries its baselines, denominator, and exclusions. "
    "For informational purposes only. Not financial advice."
)
