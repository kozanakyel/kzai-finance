"""Generate the figures and the numbers for the v3 report (docs/paper/v3/main.typ).

Every number the paper quotes is computed here from production rows (read-only) and written
to `metrics.json`, except two one-off measurements kept beside this script as JSON because
their rows were never stored or were deleted on purpose: the live preview of the new paper
(`preview_paper_2026-11-08.json`) and the full test day on SOLUSDT (`sol_day_2026-11-08.json`).

Run (from the repo root):
    venv/Scripts/python.exe docs/paper/v3/figures/make_figures.py
    venv/Scripts/python.exe docs/paper/v3/figures/make_figures.py --dump rows.json   # also save the rows
    venv/Scripts/python.exe docs/paper/v3/figures/make_figures.py --cache rows.json  # offline, from saved rows
"""
from __future__ import annotations

import argparse
import asyncio
import json
import math
import statistics as st
import sys
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta
from decimal import Decimal
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.dates as mdates  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch  # noqa: E402

REPO = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(REPO))
OUT = Path(__file__).resolve().parent

V2, V3 = "crowd-v2", "crowd-v3"
WINDOW = ("2026-10-04", "2026-11-08")
THRESHOLD = 1.0                       # the repo's DIRECTION_THRESHOLD_PCT

BLUE = "#2a78d6"
ORANGE = "#eb6834"
RED = "#e34948"
GREEN = "#2f8a4f"
TEAL = "#0d6b6e"
SAND = "#b9ad97"
NEUTRAL = "#c3c2b7"
GRID = "#e1e0d9"
INK = "#0b0b0b"
INK2 = "#52514e"
MUTED = "#898781"
PAPER = "#f7f5ef"

plt.rcParams.update({
    "font.family": "sans-serif", "font.size": 7.5, "axes.edgecolor": NEUTRAL, "axes.linewidth": 0.6,
    "axes.labelcolor": INK2, "xtick.color": MUTED, "ytick.color": MUTED, "xtick.labelsize": 7,
    "ytick.labelsize": 7, "text.color": INK, "svg.fonttype": "path", "figure.dpi": 200,
})
COL_W, FULL_W = 3.35, 7.0
ARCH = ["cautious_investor", "fomo_trader", "methodical_investor", "speculator", "panic_seller", "whale_accumulator"]
ARCH_LABEL = {"cautious_investor": "cautious", "fomo_trader": "FOMO", "methodical_investor": "methodical",
              "speculator": "speculator", "panic_seller": "panic", "whale_accumulator": "whale"}
ARCH_COLOR = {"cautious_investor": "#2a78d6", "fomo_trader": "#eb6834", "methodical_investor": "#2f8a4f",
              "speculator": "#8a5bd6", "panic_seller": "#e34948", "whale_accumulator": "#52514e"}

QUERIES = {
    "prices": "select date, close from prices where symbol='BTCUSDT' and date between '2026-09-26' and '2026-11-09' order by date",
    "crowd_runs": f"select run_id, population_id, simulation_date, generated_at, mode, close, n_personas, n_called, n_fallback, "
                  f"buy_usd, sell_usd, net_flow_usd, gross_flow_usd, crowd_equity_usd, flow_ratio, activity_ratio, heads_buy, "
                  f"heads_sell, heads_hold, heads_asleep, headcount_herding, capital_herding, verdict, cost_usd, belief_balance, "
                  f"n_reflex_orders from crowd_runs where symbol='BTCUSDT' and population_id in ('{V2}','{V3}') "
                  f"and simulation_date between '{WINDOW[0]}' and '{WINDOW[1]}' order by simulation_date, generated_at",
    "persona_days": f"select run_id, population_id, persona_code, archetype, simulation_date, action, order_usd, order_source, "
                    f"is_fallback, tokens_in, tokens_out, cost_usd, n_tool_calls, read, conviction, round, "
                    f"decision->>'journal' as journal, case when jsonb_typeof(evidence)='array' then jsonb_array_length(evidence) else 0 end as n_evidence "
                    f"from persona_days where symbol='BTCUSDT' and population_id in ('{V2}','{V3}') "
                    f"and simulation_date between '{WINDOW[0]}' and '{WINDOW[1]}'",
    "audits": f"select run_id, population_id, simulation_date, n_evaluated, n_match, n_judgement, n_rule_trades, n_llm_trades "
              f"from crowd_run_audits where symbol='BTCUSDT' and population_id in ('{V2}','{V3}') "
              f"and simulation_date between '{WINDOW[0]}' and '{WINDOW[1]}'",
    "messages": f"select run_id, population_id, simulation_date, round, sender, kind, recipient, length(text) as n_chars "
                f"from persona_messages where symbol='BTCUSDT' and population_id in ('{V2}','{V3}') "
                f"and simulation_date between '{WINDOW[0]}' and '{WINDOW[1]}'",
    "tool_calls": f"select run_id, population_id, simulation_date, persona_code, tool, ok from persona_tool_calls "
                  f"where symbol='BTCUSDT' and population_id in ('{V2}','{V3}') "
                  f"and simulation_date between '{WINDOW[0]}' and '{WINDOW[1]}'",
    "wakes": f"select simulation_date, slot, persona_code, looked, mood, action, (coalesce(post,'')<>'') as posted, "
             f"(dms is not null and dms::text not in ('[]','null')) as dmed, (follow is not null and follow::text<>'null') as followed, "
             f"cost_usd from persona_wakes where symbol='BTCUSDT' and population_id='{V3}' "
             f"and simulation_date between '{WINDOW[0]}' and '{WINDOW[1]}'",
    "relations": f"select simulation_date, persona_code, other_code, kind from persona_relations "
                 f"where symbol='BTCUSDT' and population_id='{V3}' order by simulation_date",
    "memories": f"select kind, count(*) as n from person_memories where symbol='BTCUSDT' and population_id='{V3}' group by kind",
    "society": f"select kind, count(*) as n from society_memories where symbol='BTCUSDT' and population_id='{V3}' group by kind",
    "personas": f"select population_id, persona_code, archetype, reads, traits from personas where population_id in ('{V2}','{V3}')",
    "newspapers": "select date, sources_ok, sources_total, (select coalesce(sum(length(value)),0) from jsonb_each_text(digest)) as digest_chars, "
                  "(select coalesce(sum(length(s->>'content')),0) from jsonb_array_elements(payload->'source_results') s) as page_chars "
                  f"from daily_newspapers where symbol='BTCUSDT' and date between '{WINDOW[0]}' and '{WINDOW[1]}' order by date",
}


def _enc(o):
    if isinstance(o, (date, datetime)):
        return o.isoformat()
    if isinstance(o, Decimal):
        return float(o)
    return str(o)


async def fetch_rows() -> dict:
    from dotenv import load_dotenv
    load_dotenv(REPO.parent / ".env", override=True)
    from sqlalchemy import text
    from sqlalchemy.ext.asyncio import create_async_engine

    from app.config.settings import settings

    eng = create_async_engine(settings.database_url)
    rows = {}
    async with eng.connect() as c:
        for key, q in QUERIES.items():
            rows[key] = [dict(r) for r in (await c.execute(text(q))).mappings().all()]
    await eng.dispose()
    return json.loads(json.dumps(rows, default=_enc, ensure_ascii=False))


# ------------------------------------------------------------------ helpers
def _d(s: str) -> date:
    return date.fromisoformat(s[:10])


def band(pct: float) -> str:
    return "UP" if pct > THRESHOLD else "DOWN" if pct < -THRESHOLD else "NEUTRAL"


BIAS = {"bullish": "UP", "bearish": "DOWN", "neutral": "NEUTRAL"}


def latest_per_day(runs: list[dict]) -> list[dict]:
    by: dict[str, dict] = {}
    for r in runs:
        k = r["simulation_date"][:10]
        if k not in by or r["generated_at"] > by[k]["generated_at"]:
            by[k] = r
    return [by[k] for k in sorted(by)]


def _r(x, n=2):
    return None if x is None else round(x, n)


def binom_tail(k: int, n: int, p: float) -> float:
    return sum(math.comb(n, i) * p ** i * (1 - p) ** (n - i) for i in range(k, n + 1))


def _despine(ax, keep=("left", "bottom")):
    for side in ("top", "right", "left", "bottom"):
        ax.spines[side].set_visible(side in keep)


def _grid(ax, axis="y"):
    ax.grid(True, axis=axis, color=GRID, linewidth=0.5)
    ax.set_axisbelow(True)


# ------------------------------------------------------------------ metrics
def compute(rows: dict) -> dict:
    px = {p["date"][:10]: float(p["close"]) for p in rows["prices"]}
    M: dict = {"window": {"first": WINDOW[0], "last": WINDOW[1]}}
    M["window"]["btc_first"] = px[WINDOW[0]]
    M["window"]["btc_last"] = px[WINDOW[1]]
    M["window"]["btc_change_pct"] = _r((px[WINDOW[1]] / px[WINDOW[0]] - 1) * 100)
    nxt = {d: px.get((_d(d) + timedelta(days=1)).isoformat()) for d in px}

    runs = {pop: latest_per_day([r for r in rows["crowd_runs"] if r["population_id"] == pop]) for pop in (V2, V3)}
    keep = {pop: {r["run_id"] for r in runs[pop]} for pop in (V2, V3)}
    days_of = {pop: [r["simulation_date"][:10] for r in runs[pop]] for pop in (V2, V3)}
    M["runs_stored"] = {pop: len([r for r in rows["crowd_runs"] if r["population_id"] == pop]) for pop in (V2, V3)}

    for pop in (V2, V3):
        R = runs[pop]
        m: dict = {"days": len(R), "mode": dict(Counter(r["mode"] for r in R))}
        m["verdicts"] = dict(Counter(r["verdict"] for r in R))
        scored = [r for r in R if nxt.get(r["simulation_date"][:10])]
        moves = [(nxt[r["simulation_date"][:10]] / px[r["simulation_date"][:10]] - 1) * 100 for r in scored]
        band_hits = sum(1 for r, mv in zip(scored, moves) if BIAS[r["verdict"]] == band(mv))
        neutral_hits = sum(1 for mv in moves if band(mv) == "NEUTRAL")
        called = [(r, mv) for r, mv in zip(scored, moves) if r["verdict"] != "neutral"]
        sign_hits = sum(1 for r, mv in called if (mv > 0) == (r["verdict"] == "bullish"))
        band_called = sum(1 for r, mv in called if BIAS[r["verdict"]] == band(mv))
        m["scored_days"] = len(scored)
        m["band_hits"] = band_hits
        m["always_neutral_hits"] = neutral_hits
        m["called"] = len(called)
        m["called_sign_right"] = sign_hits
        m["called_sign_share"] = _r(sign_hits / len(called), 3) if called else None
        m["called_band_right"] = band_called
        m["p_sign_ge"] = _r(binom_tail(sign_hits, len(called), 0.5), 3) if called else None
        m["traders_per_day"] = _r(st.mean(r["heads_buy"] + r["heads_sell"] for r in R), 1)
        m["hold_per_day"] = _r(st.mean(r["heads_hold"] for r in R), 1)
        m["asleep_per_day"] = _r(st.mean(r["heads_asleep"] for r in R), 1)
        m["abs_herding"] = _r(st.mean(abs(r["headcount_herding"]) for r in R), 3)
        m["activity_pct"] = _r(st.mean(r["activity_ratio"] for r in R) * 100, 2)
        m["gross_flow_avg"] = round(st.mean(r["gross_flow_usd"] for r in R))
        m["equity_first"] = round(R[0]["crowd_equity_usd"])
        m["equity_last"] = round(R[-1]["crowd_equity_usd"])
        m["cost_total"] = _r(sum(r["cost_usd"] for r in R), 2)
        m["cost_per_day"] = _r(sum(r["cost_usd"] for r in R) / len(R), 3)
        m["fallbacks"] = sum(r["n_fallback"] for r in R)
        m["reflex_orders"] = sum(r["n_reflex_orders"] or 0 for r in R)
        # people
        P = [p for p in rows["persona_days"] if p["run_id"] in keep[pop]]
        trades = [p for p in P if (p["action"] or "").upper() in ("BUY", "SELL")]
        per_person = Counter(p["persona_code"] for p in trades)
        people = {p["persona_code"] for p in P}
        m["person_days"] = len(P)
        m["trades"] = len(trades)
        m["never_traded"] = len(people - set(per_person))
        m["trades_by_archetype"] = {ARCH_LABEL[a]: sum(1 for p in trades if p["archetype"] == a) for a in ARCH}
        m["by_source"] = dict(Counter(p["order_source"] for p in trades))
        m["tokens_in_avg"] = round(st.mean(p["tokens_in"] for p in P if p["tokens_in"])) if any(p["tokens_in"] for p in P) else 0
        m["tokens_out_avg"] = round(st.mean(p["tokens_out"] for p in P if p["tokens_out"])) if any(p["tokens_out"] for p in P) else 0
        m["reads"] = dict(Counter(p["read"] for p in P if p["read"]))
        m["convictions"] = dict(Counter(p["conviction"] for p in P if p["conviction"]))
        # unanimity: cohort-days with >1 awake judging member, all same action
        groups = defaultdict(list)
        for p in P:
            if p["order_source"] in ("decision", "reflex", "schedule"):
                groups[(p["simulation_date"][:10], p["archetype"])].append((p["action"] or "").upper())
        multi = [g for g in groups.values() if len(g) > 1]
        m["cohort_days"] = len(multi)
        m["cohort_days_unanimous"] = sum(1 for g in multi if len(set(g)) == 1)
        acting = [g for g in multi if any(a in ("BUY", "SELL") for a in g)]
        m["cohort_days_acting"] = len(acting)
        m["cohort_days_acting_unanimous"] = sum(1 for g in acting if len(set(g)) == 1)
        # audit (the checklist rule table on the same inputs)
        A = [a for a in rows["audits"] if a["run_id"] in keep[pop]]
        m["audit_days"] = len(A)
        m["audit_evaluated"] = sum(a["n_evaluated"] for a in A)
        m["audit_match"] = sum(a["n_match"] for a in A)
        m["audit_match_share"] = _r(m["audit_match"] / m["audit_evaluated"], 3) if m["audit_evaluated"] else None
        m["audit_llm_trades"] = sum(a["n_llm_trades"] for a in A)
        m["audit_rule_trades"] = sum(a["n_rule_trades"] for a in A)
        # words
        W = [x for x in rows["messages"] if x["run_id"] in keep[pop]]
        m["messages"] = len(W)
        m["messages_by_kind"] = dict(Counter(x["kind"] for x in W))
        T = [x for x in rows["tool_calls"] if x["run_id"] in keep[pop]]
        m["tool_calls"] = len(T)
        m["tool_calls_by_tool"] = dict(Counter(x["tool"] for x in T))
        # weekly
        weeks = defaultdict(lambda: [0, set()])
        for p in trades:
            d = _d(p["simulation_date"])
            wk = (d - timedelta(days=d.weekday())).isoformat()
            weeks[wk][0] += 1
            weeks[wk][1].add(p["persona_code"])
        m["weekly"] = {k: {"trades": v[0], "traders": len(v[1])} for k, v in sorted(weeks.items())}
        m["daily"] = [{"date": r["simulation_date"][:10], "verdict": r["verdict"], "buy": r["heads_buy"],
                       "sell": r["heads_sell"], "close": px.get(r["simulation_date"][:10]),
                       "next_pct": _r((nxt[r["simulation_date"][:10]] / px[r["simulation_date"][:10]] - 1) * 100)
                       if nxt.get(r["simulation_date"][:10]) else None} for r in R]
        M[pop] = m

    # the big days of the window
    moves = {d: (nxt[d] / px[d] - 1) * 100 for d in days_of[V3] if nxt.get(d)}
    big = sorted(moves, key=lambda d: abs(moves[d]), reverse=True)[:5]
    M["big_days"] = [{"date": d, "next_pct": _r(moves[d]),
                      V2: next(r["verdict"] for r in runs[V2] if r["simulation_date"][:10] == d),
                      V3: next(r["verdict"] for r in runs[V3] if r["simulation_date"][:10] == d)} for d in big]

    # v3 society
    Wk = rows["wakes"]
    M["wakes"] = {"n": len(Wk), "looked": sum(1 for w in Wk if w["looked"]), "posts": sum(1 for w in Wk if w["posted"]),
                  "dms": sum(1 for w in Wk if w["dmed"]), "follows": sum(1 for w in Wk if w["followed"]),
                  "moods": dict(Counter(w["mood"] for w in Wk if w["mood"])),
                  "actions": dict(Counter(w["action"] for w in Wk if w["action"])),
                  "cost_total": _r(sum(w["cost_usd"] or 0 for w in Wk), 2)}
    M["wakes"]["cost_per_day"] = _r(M["wakes"]["cost_total"] / len(days_of[V3]), 3)
    rel = [r for r in rows["relations"] if WINDOW[0] <= r["simulation_date"][:10] <= WINDOW[1]]
    M["relations"] = {"n": len(rel), "by_kind": dict(Counter(r["kind"] for r in rel)),
                      "targets": dict(Counter(r["other_code"] for r in rel if r["kind"] == "follow").most_common()),
                      "edges": [[r["persona_code"], r["other_code"], r["simulation_date"][:10]] for r in rel if r["kind"] == "follow"]}
    M["memories"] = {r["kind"]: r["n"] for r in rows["memories"]}
    M["society"] = {r["kind"]: r["n"] for r in rows["society"]}

    # reading maps (as stored today: crowd-v3 carries the new map)
    for pop in (V2, V3):
        ps = [p for p in rows["personas"] if p["population_id"] == pop]
        reads = [json.loads(p["reads"]) if isinstance(p["reads"], str) else (p["reads"] or {}) for p in ps]
        M[pop]["sections_per_person"] = dict(Counter(len(r) for r in reads))
        M[pop]["full_per_person_min"] = min(sum(1 for v in r.values() if v == "full") for r in reads)
        M[pop]["geo_full"] = sum(1 for r in reads if r.get("geopolitical_global") == "full")
        M[pop]["people"] = len(ps)

    # the old paper in the window
    N = rows["newspapers"]
    M["paper_old"] = {"days": len(N), "sources_per_day": _r(st.mean(n["sources_total"] for n in N), 1),
                      "digest_chars": round(st.mean(n["digest_chars"] for n in N)),
                      "page_chars": round(st.mean(n["page_chars"] for n in N))}
    M["paper_new"] = json.loads((OUT / "preview_paper_2026-11-08.json").read_text(encoding="utf-8"))
    M["paper_new"].pop("front_page_first_lines", None)
    M["sol_day"] = json.loads((OUT / "sol_day_2026-11-08.json").read_text(encoding="utf-8"))
    M["sol_day"]["total_seconds"] = _r(sum(s["seconds"] for s in M["sol_day"]["steps"]), 1)
    M["sol_day"]["total_usd"] = _r(sum(s["usd"] for s in M["sol_day"]["steps"]), 3)
    return M


# ------------------------------------------------------------------ result figures
def fig_window(M: dict, px: dict) -> None:
    days = [d["date"] for d in M[V3]["daily"]]
    xs = [_d(d) for d in days]
    fig, (ax, ax2) = plt.subplots(2, 1, figsize=(FULL_W, 2.7), sharex=True,
                                  gridspec_kw={"height_ratios": [3, 1.25], "hspace": 0.08})
    ax.plot(xs, [px[d] / 1000 for d in days], color=INK, linewidth=1.1)
    ax.set_ylabel("BTC close, $k")
    _despine(ax)
    _grid(ax)
    for big in M["big_days"][:4]:
        d = _d(big["date"])
        up = big["next_pct"] < 0
        ax.annotate(f"{big['next_pct']:+.1f}% next day", (d, px[big["date"]] / 1000), xytext=(0, 10 if up else -14),
                    textcoords="offset points", ha="center", va="bottom" if up else "top", fontsize=6.3, color=INK2,
                    arrowprops={"arrowstyle": "-", "color": MUTED, "linewidth": 0.5})
    mk = {"bullish": ("^", GREEN), "bearish": ("v", RED), "neutral": ("o", NEUTRAL)}
    for row, pop, lab in ((1, V2, "crowd-v2"), (0, V3, "crowd-v3")):
        for d in M[pop]["daily"]:
            m, c = mk[d["verdict"]]
            ax2.scatter(_d(d["date"]), row, marker=m, s=20 if d["verdict"] != "neutral" else 7, color=c, linewidths=0)
        ax2.text(xs[0] - timedelta(days=1.6), row, lab, ha="right", va="center", fontsize=6.8, color=INK2)
    ax2.set_ylim(-0.6, 1.6)
    ax2.set_yticks([])
    _despine(ax2, keep=("bottom",))
    ax2.xaxis.set_major_formatter(mdates.DateFormatter("%d %b"))
    ax2.xaxis.set_major_locator(mdates.DayLocator(interval=4))
    fig.savefig(OUT / "fig1_window.svg", bbox_inches="tight")
    plt.close(fig)


def fig_weekly(M: dict) -> None:
    wk = sorted(set(M[V2]["weekly"]) | set(M[V3]["weekly"]))
    fig, (ax, ax2) = plt.subplots(1, 2, figsize=(FULL_W, 2.0))
    x = range(len(wk))
    a = [M[V2]["weekly"].get(w, {}).get("trades", 0) for w in wk]
    b = [M[V3]["weekly"].get(w, {}).get("trades", 0) for w in wk]
    ax.bar([i - 0.2 for i in x], a, width=0.38, color=SAND, label="crowd-v2 (live)")
    ax.bar([i + 0.2 for i in x], b, width=0.38, color=TEAL, label="crowd-v3 (backfill)")
    for i, (u, v) in enumerate(zip(a, b)):
        if u:
            ax.text(i, max(u, v) + 3, f"{round(100 * v / u)}%", ha="center", fontsize=6.3, color=INK2)
    labels = [_d(w).strftime("%d %b") for w in wk]
    labels[0] += "*"
    ax.set_xticks(list(x), labels)
    ax.set_ylabel("orders per week")
    ax.set_ylim(0, 135)
    ax.legend(frameon=False, fontsize=6.3, loc="upper left", ncol=2, bbox_to_anchor=(0, 1.13))
    _despine(ax)
    _grid(ax)
    a2 = [M[V2]["weekly"].get(w, {}).get("traders", 0) for w in wk]
    b2 = [M[V3]["weekly"].get(w, {}).get("traders", 0) for w in wk]
    ax2.plot(list(x), a2, color=SAND, marker="o", markersize=3, linewidth=1.2)
    ax2.plot(list(x), b2, color=TEAL, marker="o", markersize=3, linewidth=1.2)
    ax2.set_xticks(list(x), labels)
    ax2.set_ylabel("people who traded (of 38)")
    ax2.set_ylim(0, 38)
    _despine(ax2)
    _grid(ax2)
    fig.tight_layout(w_pad=2)
    fig.savefig(OUT / "fig2_weekly.svg", bbox_inches="tight")
    plt.close(fig)


def fig_network(M: dict) -> None:
    edges = M["relations"]["edges"]
    codes = sorted({c for e in edges for c in e[:2]})
    fig, ax = plt.subplots(figsize=(COL_W, 3.0))
    arch = {"CAUT": "cautious_investor", "FOMO": "fomo_trader", "METH": "methodical_investor", "SPEC": "speculator",
            "PANIC": "panic_seller", "WHALE": "whale_accumulator"}
    order = sorted(codes, key=lambda c: (ARCH.index(arch[c.split("-")[0]]), c))
    pos = {c: (math.cos(2 * math.pi * i / len(order) + math.pi / 2), math.sin(2 * math.pi * i / len(order) + math.pi / 2))
           for i, c in enumerate(order)}
    indeg = Counter(e[1] for e in edges)
    for a, b, _ in edges:
        ax.add_patch(FancyArrowPatch(pos[a], pos[b], arrowstyle="-|>", mutation_scale=6, color=MUTED, linewidth=0.6,
                                     shrinkA=6, shrinkB=6 + 2 * indeg[b], connectionstyle="arc3,rad=0.12"))
    for c in order:
        x, y = pos[c]
        ax.scatter(x, y, s=22 + 34 * indeg[c], color=ARCH_COLOR[arch[c.split("-")[0]]], zorder=3, linewidths=0)
        ax.text(x * 1.27, y * 1.27, c, ha="center", va="center", fontsize=5.3, color=INK2, rotation=0)
    ax.set_xlim(-1.55, 1.55)
    ax.set_ylim(-1.45, 1.45)
    ax.set_aspect("equal")
    ax.axis("off")
    fig.savefig(OUT / "fig4_network.svg", bbox_inches="tight")
    plt.close(fig)


def fig_unanimity(M: dict) -> None:
    fig, ax = plt.subplots(figsize=(COL_W, 1.9))
    labels = ["cohort-days\nunanimous", "acting cohort-days\nunanimous", "decisions a\nrule table reproduces"]
    v2 = [M[V2]["cohort_days_unanimous"] / M[V2]["cohort_days"], M[V2]["cohort_days_acting_unanimous"] / max(1, M[V2]["cohort_days_acting"]),
          M[V2]["audit_match_share"] or 0]
    v3 = [M[V3]["cohort_days_unanimous"] / M[V3]["cohort_days"], M[V3]["cohort_days_acting_unanimous"] / max(1, M[V3]["cohort_days_acting"]),
          M[V3]["audit_match_share"] or 0]
    x = range(3)
    ax.bar([i - 0.2 for i in x], [100 * v for v in v2], width=0.38, color=SAND, label="crowd-v2")
    ax.bar([i + 0.2 for i in x], [100 * v for v in v3], width=0.38, color=TEAL, label="crowd-v3")
    for i, (u, v) in enumerate(zip(v2, v3)):
        ax.text(i - 0.2, 100 * u + 2, f"{100 * u:.0f}", ha="center", fontsize=6.3, color=INK2)
        ax.text(i + 0.2, 100 * v + 2, f"{100 * v:.0f}", ha="center", fontsize=6.3, color=INK2)
    ax.set_xticks(list(x), labels, fontsize=6.4)
    ax.set_ylabel("%")
    ax.set_ylim(0, 112)
    ax.legend(frameon=False, fontsize=6.3, loc="upper right", ncol=2)
    _despine(ax)
    _grid(ax)
    fig.savefig(OUT / "fig3_unanimity.svg", bbox_inches="tight")
    plt.close(fig)


# ------------------------------------------------------------------ diagrams
# Positions are fractions of the canvas; text spacing is in inches, so lines never collide
# whatever the canvas height.
_CANVAS = {"w": FULL_W, "h": 3.0}


def _fx(inches: float) -> float:
    return inches / _CANVAS["w"]


def _fy(inches: float) -> float:
    return inches / _CANVAS["h"]


def box_height(n_lines: int) -> float:
    return _fy(0.27 + 0.118 * n_lines + 0.06)


def _box(ax, x, y, w, h, title, lines=(), face="#ffffff", edge=INK2, tc=INK, lw=0.8, fs=6.8):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0,rounding_size=0.008", facecolor=face,
                                edgecolor=edge, linewidth=lw))
    ax.text(x + _fx(0.07), y + h - _fy(0.07), title, ha="left", va="top", fontsize=fs, weight="bold", color=tc)
    for i, ln in enumerate(lines):
        ax.text(x + _fx(0.07), y + h - _fy(0.25 + 0.118 * i), ln, ha="left", va="top", fontsize=fs - 1.0, color=INK2)


def _arrow(ax, a, b, label=None, color=INK2, rad=0.0, ls="-", lpos=0.5, ldy=0.06):
    ax.add_patch(FancyArrowPatch(a, b, arrowstyle="-|>", mutation_scale=7, color=color, linewidth=0.7,
                                 connectionstyle=f"arc3,rad={rad}", linestyle=ls))
    if label:
        ax.text(a[0] + (b[0] - a[0]) * lpos, a[1] + (b[1] - a[1]) * lpos + _fy(ldy), label, ha="center",
                va="bottom", fontsize=5.8, color=MUTED)


def _canvas(w, h):
    _CANVAS["w"], _CANVAS["h"] = w, h
    fig = plt.figure(figsize=(w, h))
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")
    return fig, ax


def _band(ax, y, h, face, title, color, bottom=False):
    ax.add_patch(FancyBboxPatch((0.004, y), 0.992, h, boxstyle="round,pad=0,rounding_size=0.012", facecolor=face,
                                edgecolor="none"))
    if bottom:
        ax.text(0.015, y + _fy(0.05), title, fontsize=6.8, weight="bold", color=color, va="bottom")
    else:
        ax.text(0.015, y + h - _fy(0.07), title, fontsize=6.8, weight="bold", color=color, va="top")


def fig_architecture() -> None:
    """crowd-v2 against crowd-v3: what a person is made of, and what is around it."""
    fig, ax = _canvas(FULL_W, 2.55)
    h3 = box_height(3)
    gap = _fy(0.09)
    top = 1 - _fy(0.3)
    rows = [top - h3, top - 2 * h3 - gap, top - 3 * h3 - 2 * gap]
    for x0, title, face, col in ((0.0, "crowd-v2 · persona agents (live 4 Oct – 8 Nov)", "#f2efe7", INK2),
                                 (0.505, "crowd-v3 · written lives (since 9 Nov)", "#e6f2f2", TEAL)):
        ax.add_patch(FancyBboxPatch((x0 + 0.004, rows[2] - _fy(0.08)), 0.488, 1 - rows[2] + _fy(0.04),
                                    boxstyle="round,pad=0,rounding_size=0.012", facecolor=face, edgecolor="none"))
        ax.text(x0 + 0.018, 1 - _fy(0.08), title, fontsize=7.2, weight="bold", va="top", color=col)
    L, R_, W2 = 0.018, 0.252, 0.226
    _box(ax, L, rows[0], W2, h3, "Who the person is", ["archetype + sub-type card", "type label, thresholds", "summary of a backstory"])
    _box(ax, R_, rows[0], W2, h3, "What they see", ["paper pages, one line each", "feed, last 5 journal lines", "weekly beliefs written as rules"])
    _box(ax, L, rows[1], 0.46, h3, "One decision at the close", ["reflexes in code, then one LLM call (own tool loop)",
                                                                  "evidence checked against the input; repair turn or flagged HOLD",
                                                                  "posts and messages capped at 280 characters"])
    _box(ax, L, rows[2], W2, h3, "Society", ["fixed follows", "evening talk: three speakers", "no memory of the society"])
    _box(ax, R_, rows[2], W2, h3, "Time", ["one moment a day: the close", "Sunday: beliefs as rules", ""])
    X = 0.505
    _box(ax, X + L, rows[0], W2, h3, "Who the person is", ["a written life (2,255–3,336 words)", "life facts, social role, voice",
                                                            "no type label, no thresholds"], edge=TEAL)
    _box(ax, X + R_, rows[0], W2, h3, "What they see", ["global edition + coin desk", "14 days of journal, 8 weekly notes,",
                                                         "every monthly note; a notebook tool"], edge=TEAL)
    _box(ax, X + L, rows[1], 0.46, h3, "Decisions and words", ["a PydanticAI agent per person with its own tools (Haiku)",
                                                                "nothing checked or cut; DeepSeek Flash as fallback; prompt cache",
                                                                "Jev at the close: did you open the paper? (seeded draw)"], edge=TEAL)
    _box(ax, X + L, rows[2], W2, h3, "Society", ["follow / unfollow ledger", "everyone awake talks",
                                                  "society memory: talk of the town"], edge=TEAL)
    _box(ax, X + R_, rows[2], W2, h3, "Time", ["wake-ups at 08:00 and 16:00 UTC", "Jev decides look, mood, action",
                                                "Sunday week note, month note"], edge=TEAL)
    fig.savefig(OUT / "fig5_architecture.svg", bbox_inches="tight")
    plt.close(fig)


def fig_day() -> None:
    """One crowd-v3 day, left to right in UTC."""
    fig, ax = _canvas(FULL_W, 2.55)
    axis_y = 0.5
    ax.plot([0.03, 0.97], [axis_y, axis_y], color=NEUTRAL, linewidth=1.2)
    marks = [(0.06, "00:17 · previous close"), (0.33, "08:17"), (0.6, "16:17"), (0.92, "00:17 · close")]
    for x, t in marks:
        ax.scatter(x, axis_y, s=18, color=INK, zorder=3)
        ax.text(x + _fx(0.05), axis_y + _fy(0.04), t, ha="left", va="bottom", fontsize=6.2, color=INK2)
    hw = box_height(5)
    yw = axis_y + _fy(0.28)
    _box(ax, 0.2, yw, 0.27, hw, "Wake-up (× 38)", ["Jev: does she look? mood? action?", "a seeded draw over its probabilities",
                                                    "Haiku only when words are needed:", "note, post, DM, follow, unfollow",
                                                    "hourly price, feed, yesterday's paper"], edge=TEAL)
    _box(ax, 0.49, yw, 0.27, hw, "Wake-up (× 38)", ["the same, eight hours later",
                                                    "the morning's notes and posts", "are in what she reads",
                                                    "words only: no money moves", ""], edge=TEAL)
    _arrow(ax, (0.33, axis_y + _fy(0.02)), (0.33, yw))
    _arrow(ax, (0.6, axis_y + _fy(0.02)), (0.6, yw))
    hc = box_height(4)
    yc = axis_y - _fy(0.22) - hc
    _box(ax, 0.6, yc, 0.38, hc, "Close (money moves here)", ["prices · global edition + coin desk · sentiment",
                                                              "Jev: did you open the paper? · decide (rounds A, B)",
                                                              "ledger, verdict, analyst note · evening talk",
                                                              "Sunday: week note · month end: month note"])
    _box(ax, 0.02, yc, 0.38, hc, "What carries over to tomorrow", ["journal (14 days raw), week and month notes",
                                                                   "relations ledger (follows), society memory",
                                                                   "wallet, standing orders, stops", ""], edge=MUTED)
    _arrow(ax, (0.92, axis_y - _fy(0.02)), (0.92, yc + hc))
    _arrow(ax, (0.6, yc + hc / 2), (0.4, yc + hc / 2), "written at the close", ldy=0.03)
    fig.savefig(OUT / "fig6_day.svg", bbox_inches="tight")
    plt.close(fig)


def fig_paper(M: dict) -> None:
    """The new paper: discovery, editor, one search per beat over Treg, writers; global edition + coin desk."""
    fig, ax = _canvas(FULL_W, 2.75)
    h4 = box_height(4)
    gtop = 1 - _fy(0.06)
    gb = gtop - _fy(0.26) - h4 - _fy(0.08)
    _band(ax, gb, gtop - gb, "#e6f2f2", "GLOBAL EDITION · once a day, no coin · 7 planned searches", TEAL)
    dtop = gb - _fy(0.12)
    db = dtop - _fy(0.1) - h4 - _fy(0.26)
    _band(ax, db, dtop - db, "#f2efe7", "COIN DESK · per coin, when first asked · 5 planned searches", INK2, bottom=True)
    yg, yd = gb + _fy(0.08), db + _fy(0.24)
    cols = [(0.015, 0.165), (0.2, 0.165), (0.385, 0.215), (0.62, 0.15), (0.79, 0.195)]
    g = [("Discovery", ["2 fixed, coin-free queries", "Perplexity (direct, dated)", "and Tavily", "→ the front page"]),
         ("Editor (Haiku)", ["reads the discovery pages", "one query per beat:", "standing subject +", "the day's story, named"]),
         ("5 searches (Treg)", ["macro · Tavily", "politics · Keenable (a week)", "geopolitics · Exa", "markets · Tavily + TinyFish"]),
         ("Writers (Haiku)", ["one per section", "its own pages only", "no length limit", "sources and dates"]),
         ("Sections", ["front_page", "macro_economic", "regulatory_political", "geopolitical_global · markets"])]
    d = [("Desk editor (Haiku)", ["the coin's registry entry", "and today's front page", "→ 4 queries", ""]),
         ("Desk editor's beats", ["", "", "", ""]),
         ("5 searches", ["coin news · Tavily", "flows · Exa · technical · Keenable", "social · X (TikHub) + Perplexity",
                         "fallback: next provider, within 15"]),
         ("Writers (Haiku)", ["one per section", "", "", ""]),
         ("Sections", ["coin_news", "market_analysis", "technical_trading", "social_pulse"])]
    for (x, w), (title, lines) in zip(cols, g):
        _box(ax, x, yg, w, h4, title, lines, edge=TEAL)
    for i, ((x, w), (title, lines)) in enumerate(zip(cols, d)):
        if i == 1:
            continue
        _box(ax, x, yd, w, h4, title, lines)
    for y in (yg + h4 / 2, yd + h4 / 2):
        for i in range(4):
            if y == yd + h4 / 2 and i in (0, 1):
                continue
            a = cols[i][0] + cols[i][1]
            _arrow(ax, (a, y), (cols[i + 1][0], y))
    _arrow(ax, (cols[0][0] + cols[0][1], yd + h4 / 2), (cols[2][0], yd + h4 / 2))
    _arrow(ax, (cols[4][0] + 0.05, yg), (cols[0][0] + 0.08, yd + h4), "the written front page", rad=-0.06, ls="--", lpos=0.62)
    fig.savefig(OUT / "fig7_paper.svg", bbox_inches="tight")
    plt.close(fig)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--cache", type=Path, help="read the rows from this JSON instead of the database")
    ap.add_argument("--dump", type=Path, help="also save the rows read from the database to this JSON")
    args = ap.parse_args()
    if args.cache:
        rows = json.loads(args.cache.read_text(encoding="utf-8"))
    else:
        rows = asyncio.run(fetch_rows())
        if args.dump:
            args.dump.write_text(json.dumps(rows, ensure_ascii=False), encoding="utf-8")
    M = compute(rows)
    px = {p["date"][:10]: float(p["close"]) for p in rows["prices"]}
    (OUT / "metrics.json").write_text(json.dumps(M, indent=1, ensure_ascii=False), encoding="utf-8")
    fig_window(M, px)
    fig_weekly(M)
    fig_unanimity(M)
    fig_network(M)
    fig_architecture()
    fig_day()
    fig_paper(M)
    print(f"window {M['window']['first']}..{M['window']['last']}  v2 days={M[V2]['days']} v3 days={M[V3]['days']}  wrote metrics.json + 7 figures")


if __name__ == "__main__":
    main()
