"""GA Calibration — the plan 009 (M3) dashboard.

Renders calibration runs the ``engine-calibrate`` CLI produced: convergence,
the walk-forward verdict (the M3 exit criterion), per-metric contributions and
the gene deltas. This page launches nothing — a calibration is minutes of
blocking numpy compute, so it lives in the CLI (plan 009 D10); the page reads
artifacts only, at $0, and shows the exact command to run one.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

import streamlit as st

from app.calibration_service import list_calibration_runs, load_generations, load_result
from app.components.charts import (
    distance_contributions,
    fitness_comparison,
    ga_convergence,
)
from app.components.ui import page_setup

page_setup("GA Calibration", "🎯")
st.title("GA Calibration")
st.caption(
    "The genetic algorithm searches the engine's 29-gene θ space against real "
    "market statistics, then a walk-forward gate re-scores the winner on a "
    "holdout window it never saw. Runs happen in the CLI; this page reads their "
    "artifacts — zero LLM, zero cost."
)

CLI_COMMAND = "venv/Scripts/python.exe main.py engine-calibrate --symbol BTCUSDT"

runs = list_calibration_runs()

if not runs:
    st.info(
        "No calibration runs yet. Start one from the CLI — it takes minutes of "
        "pure-numpy compute and costs $0:"
    )
    st.code(CLI_COMMAND, language="bash")
    st.caption(
        "The run streams `generations.jsonl` as it converges — reload this page "
        "to watch it live. For informational purposes only. Not financial advice."
    )
    st.stop()

# ── Run selector ─────────────────────────────────────────────────────────────
with st.sidebar:
    st.subheader("Calibration runs")
    labels = {
        run["name"]: f"{run['name']}  "
        f"({'complete' if run['complete'] else 'in progress'}, "
        f"{run['generations_logged']} gen)"
        for run in runs
    }
    # Stable key: without it, a live run logging a new generation would reset
    # the widget to the newest run on every ~30s cache refresh.
    chosen_name = st.selectbox(
        "Run",
        [run["name"] for run in runs],
        format_func=lambda name: labels[name],
        key="ga_run_select",
    )
    st.caption("Newest first. Live runs refresh here within ~30s.")
    with st.expander("Run a new calibration"):
        st.code(CLI_COMMAND, language="bash")
        st.caption(
            "CLI-only by design: a full run is minutes of blocking compute — "
            "Streamlit would kill it on any page interaction."
        )

run = next(r for r in runs if r["name"] == chosen_name)
generations = load_generations(run["path"])
result = load_result(run["path"])

# ── Verdict ──────────────────────────────────────────────────────────────────
if result is None:
    st.info(
        f"**In progress** — {len(generations)} generation(s) logged so far. "
        "The walk-forward verdict lands in `result.json` when the run finishes "
        "(or never, if it was aborted). The convergence chart below is live."
    )
else:
    verdict_met = result["verdict"] == "MET"
    if verdict_met:
        st.success(
            "**Exit criterion (M3) MET** — the calibrated θ beats the tuned "
            "default on the holdout window it never saw (fresh seeds, most "
            "recent closes)."
        )
    else:
        st.error(
            "**Exit criterion (M3) NOT MET** — the calibrated θ wins in-sample "
            "but not on the holdout window. An honest negative: the GA overfit "
            "its calibration window or its seeds."
        )
    meta1, meta2, meta3, meta4 = st.columns(4)
    meta1.metric("Symbol", result["symbol"])
    meta2.metric(
        "Windows",
        f"A {result['closes_loaded'] - result['holdout']} / B {result['holdout']}",
        help="Calibration window A / holdout window B, in daily closes. "
        "B is the most recent segment — true walk-forward.",
    )
    config = result["config"]
    meta3.metric(
        "GA",
        f"{config['population_size']}×{config['generations']}",
        help=f"population × generations · tournament k={config['tournament_k']} · "
        f"crossover {config['crossover_rate']} · mutation {config['mutation_rate']} · "
        f"elitism {config['elite_count']} · {config['replications']} replications/θ",
    )
    meta4.metric(
        "Elapsed",
        f"{result['elapsed_seconds'] / 60:.1f} min",
        help="Pure numpy + stdlib stylized facts. Zero LLM calls.",
    )

# ── Convergence ──────────────────────────────────────────────────────────────
st.subheader("Convergence")
st.plotly_chart(
    ga_convergence(
        [g["generation"] for g in generations],
        [g["best_fitness"] for g in generations],
        [g["mean_fitness"] for g in generations],
    ),
    config={"displayModeBar": False},
)
if generations:
    last = generations[-1]
    st.caption(
        f"Fitness = mean stylized-facts distance to the calibration window "
        f"(lower is better). Generation {last['generation'] + 1}: best "
        f"{last['best_fitness']:.4f}, population mean {last['mean_fitness']:.4f}, "
        f"{last['evaluations']} engine runs so far. The gold line can only fall — "
        "elitism carries the best θ forward unchanged."
    )

if result is not None:
    walk_forward = result["walk_forward"]

    # ── The verdict, quantified ──────────────────────────────────────────────
    st.subheader("Calibrated vs default — both windows")
    st.plotly_chart(
        fitness_comparison(
            walk_forward["calibrated_in_sample"]["fitness"],
            walk_forward["default_in_sample"]["fitness"],
            walk_forward["calibrated_out_of_sample"]["fitness"],
            walk_forward["default_out_of_sample"]["fitness"],
        ),
        config={"displayModeBar": False},
    )
    st.caption(
        "In-sample the GA can only win (it optimized window A directly, and the "
        "default θ was its starting individual). **Out-of-sample is the claim**: "
        "window B's closes and the engine seeds are both fresh. "
        f"Holdout seeds start at {walk_forward['holdout_seed_base']}."
    )

    # ── What still separates the engine from the real market ─────────────────
    st.subheader("Remaining distance, by stylized fact (out-of-sample)")
    st.plotly_chart(
        distance_contributions(
            walk_forward["calibrated_out_of_sample"]["mean_contributions"],
            walk_forward["default_out_of_sample"]["mean_contributions"],
        ),
        config={"displayModeBar": False},
    )
    st.caption(
        "Weighted contribution of each metric to the holdout distance — where "
        "the calibrated engine still misses the real fingerprint, next to the "
        "default's misses."
    )

    # ── Gene deltas ──────────────────────────────────────────────────────────
    st.subheader("What the GA changed")
    moved = [d for d in result["gene_deltas"] if abs(d["delta"]) > 1e-9]
    if moved:
        st.dataframe(
            [
                {
                    "gene": d["name"],
                    "tuned default": f"{d['default']:.4f}",
                    "calibrated": f"{d['calibrated']:.4f}",
                    "delta": f"{d['delta']:+.4f}",
                }
                for d in sorted(moved, key=lambda d: -abs(d["delta"]))
            ],
            hide_index=True,
            height=380,
        )
        st.caption(
            f"{len(moved)} of {len(result['gene_deltas'])} genes moved from the "
            "plan-006 tuned defaults. The defaults themselves stay pinned — a "
            "calibrated θ is an explicit artifact, adopted deliberately, never a "
            "silent re-baseline."
        )
    else:
        st.caption("The GA returned the tuned default θ unchanged.")

    # ── Winner consumption (D9) ──────────────────────────────────────────────
    with st.expander("Calibrated θ (JSON) — use it anywhere"):
        st.code(json.dumps(result["best_params"], indent=2), language="json")
        st.code(
            f"venv/Scripts/python.exe main.py engine-realism --symbol "
            f"{result['symbol']} --params-file "
            f"outputs/calibration/{run['name']}/theta.json",
            language="bash",
        )
        st.caption(
            "The same θ is stored beside the run as `theta.json`. It can also be "
            "eyeballed in the Population Engine playground by setting the dials."
        )

st.divider()
st.caption(
    "The GA calibrates *unconditional* market statistics (fat tails, volatility "
    "clustering) — it does not tune price predictions. Everything on this page "
    "is read from run artifacts on disk: zero LLM calls, zero cost, and a NOT "
    "MET verdict is published as readily as a MET one. For informational "
    "purposes only. Not financial advice."
)
