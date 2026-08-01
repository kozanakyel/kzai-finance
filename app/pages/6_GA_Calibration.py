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
from app.services import get_calibration_runs

page_setup("GA Calibration", "🎯")
st.title("GA Calibration")
st.caption(
    "The genetic algorithm searches the engine's 29-gene θ space against real "
    "market statistics, then a walk-forward gate re-scores the winner on a "
    "holdout window it never saw. Runs happen in the CLI; this page reads their "
    "artifacts — zero LLM, zero cost."
)

CLI_COMMAND = "venv/Scripts/python.exe main.py engine-calibrate --symbol BTCUSDT"

# ── Merge DB rows with the local file scan (plan 010 D8) ─────────────────────
# DB rows are the deploy-independent record of completed runs; the file scan
# adds live in-progress runs and the generations.jsonl convergence log. Dedupe
# key is the run directory name; a run present in both renders from the DB.
file_runs = list_calibration_runs()
runs = [dict(run, db_record=None) for run in file_runs]
try:
    db_records = get_calibration_runs()
except Exception:  # DB unreachable — the page still works from files alone
    db_records = []
by_name = {run["name"]: run for run in runs}
for record in db_records:
    name = record.run_dir or f"{record.symbol}_{record.generated_at:%Y%m%d_%H%M%S}"
    if name in by_name:
        by_name[name]["db_record"] = record
    else:
        runs.append({
            "name": name,
            "path": None,  # no local artifacts — DB-only (e.g. another machine)
            "complete": True,
            "generations_logged": 0,
            "db_record": record,
        })
runs.sort(key=lambda run: run["name"], reverse=True)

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
def _source_of(run: dict) -> str | None:
    """Data source of a run, when knowable (DB rows always carry it)."""
    return run["db_record"].source if run["db_record"] is not None else None


def _is_synthetic(run: dict) -> bool:
    return (_source_of(run) or "").startswith("fake:")


with st.sidebar:
    st.subheader("Calibration runs")
    def _label(run: dict) -> str:
        fake_mark = "  ⚠ synthetic data" if _is_synthetic(run) else ""
        if run["path"] is None:
            return f"{run['name']}  (complete, DB record){fake_mark}"
        state = "complete" if run["complete"] else "in progress"
        db_mark = " ✓DB" if run["db_record"] is not None else ""
        return f"{run['name']}  ({state}, {run['generations_logged']} gen{db_mark}){fake_mark}"

    labels = {run["name"]: _label(run) for run in runs}
    # Default to the newest run on REAL data — a fake-source smoke run must
    # never be the first thing this page presents (the plan 012 incident).
    default_index = next(
        (i for i, r in enumerate(runs) if not _is_synthetic(r)), 0
    )
    # Stable key: without it, a live run logging a new generation would reset
    # the widget to the newest run on every ~30s cache refresh.
    chosen_name = st.selectbox(
        "Run",
        [run["name"] for run in runs],
        index=default_index,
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
generations = load_generations(run["path"]) if run["path"] is not None else []
# DB precedence for completed runs: the stored payload IS the result.json
# content, so both sources render identically (plan 010 D1/D8).
if run["db_record"] is not None:
    result = run["db_record"].payload
else:
    result = load_result(run["path"]) if run["path"] is not None else None

# ── Verdict ──────────────────────────────────────────────────────────────────
if result is None:
    st.info(
        f"**In progress** — {len(generations)} generation(s) logged so far. "
        "The walk-forward verdict lands in `result.json` when the run finishes "
        "(or never, if it was aborted). The convergence chart below is live."
    )
else:
    verdict_met = result["verdict"] == "MET"
    run_source = _source_of(run) or result.get("source", "")
    if str(run_source).startswith("fake:"):
        st.warning(
            f"**Synthetic-data run** (`source: {run_source}`) — this calibration "
            "never saw a real market, so its verdict says nothing about the M3 "
            "exit criterion. Smoke/test artifact only; production θ adoption "
            "excludes it (plan 012)."
        )
    if verdict_met and not str(run_source).startswith("fake:"):
        st.success(
            "**Exit criterion (M3) MET** — the calibrated θ beats the tuned "
            "default on the holdout window it never saw (fresh seeds, most "
            "recent closes)."
        )
    elif verdict_met:
        st.info(
            "**Walk-forward gate passed within the synthetic data** — reported "
            "for completeness; it does not claim the M3 exit criterion."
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
    st.caption(f"Price-data source: `{run_source or 'unknown'}`")

# ── Convergence ──────────────────────────────────────────────────────────────
st.subheader("Convergence")
if not generations:
    st.caption(
        "No local `generations.jsonl` for this run — the convergence log stays "
        "on the machine that ran the calibration (only the verdict is stored in "
        "the DB). The result panels below are complete."
    )
else:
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
        if run["path"] is not None:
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
        else:
            st.caption(
                "DB-only run: save the JSON above to a file and pass it with "
                "`--params-file`. When this run has a MET verdict it is also picked "
                "up automatically by `engine-forecast` and the daily runner."
            )

st.divider()
st.caption(
    "The GA calibrates *unconditional* market statistics (fat tails, volatility "
    "clustering) — it does not tune price predictions. Everything on this page "
    "is read from run artifacts on disk: zero LLM calls, zero cost, and a NOT "
    "MET verdict is published as readily as a MET one. For informational "
    "purposes only. Not financial advice."
)
