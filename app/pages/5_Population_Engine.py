"""Population Engine — the plan 008 playground.

Signal and θ sliders drive the pure-numpy engine (plan 006) live through the
plan 007 tilt: slider-θ is the base, the four signals tilt it, one code path
for both hand-set and LLM-mapped values. Everything here is ephemeral — widget
state, one session-held mapper result, deterministic cache entries. Nothing is
persisted, nothing is scored, and the only way to spend money is the single
confirm-gated mapper button.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

import streamlit as st

from ai.engine import ARCHETYPE_ORDER, STATE_ORDER, EngineParams
from ai.engine.parameter_mapping import signals_to_params
from ai.schemas.simulation.engine_mapping import EngineParameterSignals
from app.components.charts import (
    engine_price_paths,
    herding_strip,
    returns_histogram,
    state_fractions_area,
)
from app.components.ui import na, page_setup
from app.engine_service import realism_cached, run_engine_cached, run_llm_mapper_today
from app.services import get_prices, get_symbols

page_setup("Population Engine", "🧬")
st.title("Population Engine")
st.caption(
    "A live sandbox over the numeric crowd simulator: 384 behavioral agents, "
    "seeded and deterministic, zero LLM. Set today's read by hand — or pay one "
    "gated call to let the mapper set it from real context."
)

DEFAULTS = EngineParams()

# Widget defaults live in session_state (not in the slider calls) so both the
# mapper and the reset button can set them programmatically without tripping
# Streamlit's "default value + Session State" warning.
SLIDER_DEFAULTS: dict[str, float] = {
    "sig_excitement": 0.0,
    "sig_bias": 0.0,
    "sig_shock": 0.0,
    "sig_uncertainty": 0.0,
    "theta_herding": DEFAULTS.herding_threshold,
    "theta_imitation": DEFAULTS.imitation_strength,
    "theta_noise": DEFAULTS.noise_sigma,
    **{
        f"share_{a.value}": round(share, 3)
        for a, share in zip(ARCHETYPE_ORDER, DEFAULTS.population_shares)
    },
}


def _snap(value: float, step: float, lo: float, hi: float) -> float:
    """Align a mapper signal to the slider grid so the widget accepts it."""
    return min(hi, max(lo, round(round(value / step) * step, 4)))


# The mapper button can't write slider keys directly — those widgets are already
# instantiated by the time it runs. It parks the result and reruns; this block
# executes before any widget exists, so the writes are legal.
_pending = st.session_state.pop("_mapper_pending", None)
if _pending is not None:
    st.session_state["engine_mapper_result"] = _pending
    st.session_state["sig_excitement"] = _snap(_pending.signals.crowd_excitement, 0.05, -1.0, 1.0)
    st.session_state["sig_bias"] = _snap(_pending.signals.directional_bias, 0.05, -1.0, 1.0)
    st.session_state["sig_shock"] = _snap(_pending.signals.news_shock, 0.05, 0.0, 1.0)
    st.session_state["sig_uncertainty"] = _snap(_pending.signals.uncertainty, 0.05, 0.0, 1.0)

for _key, _default in SLIDER_DEFAULTS.items():
    st.session_state.setdefault(_key, _default)


def _reset_all() -> None:
    for key, default in SLIDER_DEFAULTS.items():
        st.session_state[key] = default
    st.session_state.pop("engine_mapper_result", None)


# ── Sidebar — every control is $0 ────────────────────────────────────────────
with st.sidebar:
    st.subheader("Today's read (signals)")
    st.caption("The four things a news day can justify — the plan 007 interface.")
    sig_excitement = st.slider(
        "crowd_excitement", -1.0, 1.0, step=0.05, key="sig_excitement",
        help="fear ↔ euphoria: scales imitation and lowers the herding threshold",
    )
    sig_bias = st.slider(
        "directional_bias", -1.0, 1.0, step=0.05, key="sig_bias",
        help="bearish ↔ bullish: shifts the entry/exit eagerness thresholds",
    )
    sig_shock = st.slider(
        "news_shock", 0.0, 1.0, step=0.05, key="sig_shock",
        help="calm ↔ major-event day: scales noise and how much of the crowd is active",
    )
    sig_uncertainty = st.slider(
        "uncertainty", 0.0, 1.0, step=0.05, key="sig_uncertainty",
        help="consensus ↔ disagreement: thins whale dominance, weakens trend following",
    )

    with st.expander("Behavioral dials (θ base)"):
        theta_herding = st.slider(
            "herding_threshold", 0.05, 0.9, step=0.01, key="theta_herding",
            help="how much net crowd pressure it takes before agents start imitating",
        )
        theta_imitation = st.slider(
            "imitation_strength", 0.0, 1.0, step=0.01, key="theta_imitation",
            help="how hard agents copy the herd once the threshold is crossed",
        )
        theta_noise = st.slider(
            "noise_sigma", 0.0, 0.05, step=0.001, key="theta_noise", format="%.3f",
            help="idiosyncratic per-step price noise",
        )

    with st.expander("Who is the crowd"):
        st.caption("Population shares renormalize to sum to 1 — ratios are what you set.")
        share_values: list[float] = []
        for archetype in ARCHETYPE_ORDER:
            share_values.append(
                st.slider(
                    archetype.value.replace("_", " "), 0.005, 0.6, step=0.005,
                    key=f"share_{archetype.value}", format="%.3f",
                )
            )

    st.subheader("Run")
    seed = int(st.number_input("seed", min_value=0, value=42, step=1))
    replications = st.slider(
        "replications", 1, 10, 3,
        help="The CLI realism reports use 10; 3 keeps dragging sliders ~instant.",
    )
    steps = st.slider("steps", 100, 1000, 400, 50)
    symbol = st.selectbox("Real symbol (realism reference)", get_symbols())

    st.button("Reset to tuned defaults", on_click=_reset_all)

# ── θ assembly: sliders are the base, signals tilt it (one code path) ────────
base = EngineParams(
    **{
        **DEFAULTS.model_dump(),
        "herding_threshold": theta_herding,
        "imitation_strength": theta_imitation,
        "noise_sigma": theta_noise,
        "population_shares": share_values,
    }
)
signals = EngineParameterSignals(
    crowd_excitement=sig_excitement,
    directional_bias=sig_bias,
    news_shock=sig_shock,
    uncertainty=sig_uncertainty,
)
params = signals_to_params(signals, base=base)
seeds = tuple(seed + k for k in range(replications))  # engine-map CLI convention
results = run_engine_cached(params.model_dump_json(), seeds, steps)

# ── The one paid action ──────────────────────────────────────────────────────
with st.container(border=True):
    st.markdown("**Map today's context** — let the LLM set the four sliders")
    st.info(
        "This makes **1 mini-class LLM call ≈ $0.005**. It reads today's persisted "
        f"prices/sentiment/news for **{symbol}** and returns the four signals plus a "
        "rationale. The engine itself stays zero-LLM either way."
    )
    confirmed = st.checkbox("I understand this spends ≈ $0.005 of LLM credit")
    if st.button("Map today's context", type="primary", disabled=not confirmed):
        with st.status("Context → mapper → signals…", expanded=False) as status:
            mapped = run_llm_mapper_today(symbol)
            status.update(label="Mapped", state="complete")
        st.session_state["_mapper_pending"] = mapped
        st.rerun()

    mapper_result = st.session_state.get("engine_mapper_result")
    if mapper_result is not None:
        if mapper_result.fallback:
            st.warning(
                "The mapper failed — it returned neutral signals and the default θ. "
                f"Rationale: {mapper_result.signals.rationale}"
            )
        elif mapper_result.signals.rationale:
            st.info(f"**Mapper rationale:** {mapper_result.signals.rationale}")
        st.caption(
            "Session-only: this result is never persisted and disappears on refresh."
        )

# ── Effective θ: signals echo + the genes that moved ─────────────────────────
st.subheader("Effective θ")
cols = st.columns(4)
cols[0].metric("crowd_excitement", f"{sig_excitement:+.2f}")
cols[1].metric("directional_bias", f"{sig_bias:+.2f}")
cols[2].metric("news_shock", f"{sig_shock:.2f}")
cols[3].metric("uncertainty", f"{sig_uncertainty:.2f}")

from main import _engine_gene_deltas  # noqa: E402 — lazy: keeps first paint fast


def _fmt_gene(value: object) -> str:
    if isinstance(value, list):
        return ", ".join(f"{float(v):.3f}" for v in value)
    return f"{float(value):.4f}"


deltas = _engine_gene_deltas(params, DEFAULTS)
if deltas:
    st.dataframe(
        [
            {"gene": name, "tuned default": _fmt_gene(dv), "current": _fmt_gene(cv)}
            for name, dv, cv in deltas
        ],
        hide_index=True,
    )
    st.caption(
        "Deltas vs the plan-006 realism-tuned defaults — θ-dial moves and signal "
        "tilts both show here."
    )
else:
    st.caption("Neutral — exactly the plan-006 tuned θ. Nothing moved.")

# ── Simulated price paths ────────────────────────────────────────────────────
st.subheader("Simulated price paths")
st.plotly_chart(
    engine_price_paths([r.prices for r in results], list(seeds)),
    config={"displayModeBar": False},
)
elapsed = sum(r.elapsed_ms for r in results)
st.caption(
    f"{replications} run(s) × {steps} steps, seeds {seeds[0]}–{seeds[-1]}, "
    f"simulated in {elapsed:.0f} ms — pure numpy, zero LLM. Same sliders + same "
    "seed = the same picture, always."
)

# ── Crowd state evolution ────────────────────────────────────────────────────
st.subheader("Crowd state evolution")
chosen_seed = st.selectbox("Seed to inspect", list(seeds))
chosen = results[list(seeds).index(chosen_seed)]
st.plotly_chart(
    state_fractions_area(chosen.state_fractions, [s.value for s in STATE_ORDER]),
    config={"displayModeBar": False},
)
st.caption("Capital-weighted: a whale's state moves more area than a retail agent's.")
st.plotly_chart(
    herding_strip(chosen.herding_direction, chosen.herding_intensity),
    config={"displayModeBar": False},
)
st.caption("Herding per step — direction × intensity; green herds buy, red herds sell.")

# ── Realism vs the real market ───────────────────────────────────────────────
st.subheader(f"Realism vs {symbol}")
closes = tuple(p.close for p in get_prices(symbol))
if len(closes) < 2:
    st.info(
        f"No stored price history for {symbol} — run the daily pipeline first. "
        "The engine charts above work without it."
    )
else:
    report = realism_cached(params.model_dump_json(), seeds, steps, closes)
    default_report = realism_cached(DEFAULTS.model_dump_json(), seeds, steps, closes)
    delta = report.mean_distance - default_report.mean_distance
    r1, r2, r3 = st.columns(3)
    r1.metric(
        "Realism distance (this θ)",
        f"{report.mean_distance:.4f}",
        delta=f"{delta:+.4f} vs tuned default",
        delta_color="inverse",
        help="Stylized-facts distance to the real closes; 0 = identical fingerprint.",
    )
    r2.metric("Tuned-default reference", f"{default_report.mean_distance:.4f}")
    r3.metric(
        "Excess kurtosis (sim vs real)",
        na(report.mean_excess_kurtosis, "{:.3f}"),
        delta=None,
        help=f"Real {symbol}: {na(report.real_report.excess_kurtosis, '{:.3f}')}",
    )
    st.caption(
        "abs-return ACF (volatility clustering) — mean across runs: "
        + " · ".join(
            f"lag {lag}: {na(report.mean_acf_abs.get(lag), '{:.3f}')}"
            for lag in (1, 5, 10, 20)
        )
        + f" — {replications} replication(s); the CLI exit-criterion report uses 10."
    )
    h1, h2 = st.columns(2)
    with h1:
        st.plotly_chart(
            returns_histogram(results[0].prices), config={"displayModeBar": False}
        )
        st.caption(f"Simulated log returns (seed {seeds[0]})")
    with h2:
        st.plotly_chart(
            returns_histogram(list(closes[-(steps + 1):])),
            config={"displayModeBar": False},
        )
        st.caption(f"Real {symbol} log returns (last {min(len(closes) - 1, steps)} days)")

st.divider()
st.caption(
    "The engine reproduces *unconditional* market statistics (fat tails, volatility "
    "clustering) from behavioral feedback — it does not predict price direction. "
    "Everything on this page is ephemeral: nothing is persisted, nothing enters the "
    "track record, and no LLM is called unless you click the gated button above. "
    "For informational purposes only. Not financial advice."
)
