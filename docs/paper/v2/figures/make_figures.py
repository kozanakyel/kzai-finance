"""Generate the figures and the numbers for the v2 post-mortem paper (docs/paper/v2/main.typ).

Unlike the v1 paper, every number here is recomputed from rows that still exist:
`crowd_runs`, `persona_days`, `personas` and `crowd_run_audits` are append-only, and the
bridge window's `simulation_runs` survived the 2026-09-18 chain removal. The script reads
production read-only, scores the record the way the repo's evaluators do (latest run per
day, ±1% band), and writes `metrics.json` (every number the paper quotes) plus the SVGs.

Run (from the repo root):
    venv/Scripts/python.exe docs/paper/v2/figures/make_figures.py
    venv/Scripts/python.exe docs/paper/v2/figures/make_figures.py --dump rows.json   # also save the rows
    venv/Scripts/python.exe docs/paper/v2/figures/make_figures.py --cache rows.json  # offline, from saved rows
"""
from __future__ import annotations

import argparse
import asyncio
import itertools
import json
import re
import statistics as st
import sys
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta
from decimal import Decimal
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import numpy as np

REPO = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(REPO))
OUT = Path(__file__).resolve().parent

V2 = "btc-v1"            # the population KZAI v2 ran (named before the product was renumbered)
V3 = "btc-v2"
WINDOW = ("2026-09-17", "2026-10-03")
BRIDGE = ("2026-08-15", "2026-09-15")
THRESHOLD = 1.0          # the repo's DIRECTION_THRESHOLD_PCT
MIN_ORDER_USD = 5.0      # core/crowd/ledger.py

# --- palette: the v1 paper's, so the two read as one series -------------------
BLUE = "#2a78d6"
ORANGE = "#eb6834"
RED = "#e34948"
NEUTRAL = "#c3c2b7"
GRID = "#e1e0d9"
INK = "#0b0b0b"
INK2 = "#52514e"
MUTED = "#898781"

plt.rcParams.update({
    "font.family": "sans-serif",
    "font.size": 7.5,
    "axes.edgecolor": NEUTRAL,
    "axes.linewidth": 0.6,
    "axes.labelcolor": INK2,
    "xtick.color": MUTED,
    "ytick.color": MUTED,
    "xtick.labelsize": 7,
    "ytick.labelsize": 7,
    "text.color": INK,
    "svg.fonttype": "path",
    "figure.dpi": 200,
})
COL_W = 3.35
FULL_W = 7.0

QUERIES = {
    "prices": "select date, close from prices where symbol='BTCUSDT' "
              "and date between '2026-08-10' and '2026-10-08' order by date",
    "newspapers": "select date, sources_ok, sources_total from daily_newspapers "
                  "where symbol='BTCUSDT' and date between '2026-08-10' and '2026-10-08' order by date",
    "crowd_runs": "select * from crowd_runs where symbol='BTCUSDT' order by simulation_date, generated_at",
    "persona_days": "select * from persona_days where symbol='BTCUSDT' order by simulation_date, persona_code",
    "personas": "select * from personas order by population_id, persona_code",
    "audits": "select * from crowd_run_audits order by simulation_date",
    "simulation_runs": "select * from simulation_runs where symbol='BTCUSDT' order by simulation_date, generated_at",
}


def _enc(o):
    if isinstance(o, (date, datetime)):
        return o.isoformat()
    if isinstance(o, Decimal):
        return float(o)
    return str(o)


async def fetch_rows() -> dict:
    from dotenv import load_dotenv
    load_dotenv(REPO / ".env", override=True)
    from sqlalchemy import text
    from sqlalchemy.ext.asyncio import create_async_engine
    from core.config.settings import settings

    eng = create_async_engine(settings.database_url)
    rows = {}
    async with eng.connect() as c:
        for key, q in QUERIES.items():
            rows[key] = [dict(r) for r in (await c.execute(text(q))).mappings().all()]
    await eng.dispose()
    # one JSON round-trip so dates/decimals look the same whether live or cached
    return json.loads(json.dumps(rows, default=_enc, ensure_ascii=False))


# ------------------------------------------------------------------ helpers
def _d(s: str) -> date:
    return date.fromisoformat(s[:10])


def _next(s: str, k: int = 1) -> str:
    return (_d(s) + timedelta(days=k)).isoformat()


def band(pct: float) -> str:
    return "UP" if pct > THRESHOLD else "DOWN" if pct < -THRESHOLD else "NEUTRAL"


BIAS = {"bullish": "UP", "bearish": "DOWN", "neutral": "NEUTRAL"}


def latest_per_day(runs: list[dict]) -> list[dict]:
    by: dict[str, dict] = {}
    for r in runs:
        k = r["simulation_date"]
        if k not in by or r["generated_at"] > by[k]["generated_at"]:
            by[k] = r
    return [by[k] for k in sorted(by)]


def corr(x, y) -> float | None:
    if len(x) < 3:
        return None
    mx, my = st.mean(x), st.mean(y)
    num = sum((a - mx) * (b - my) for a, b in zip(x, y))
    den = (sum((a - mx) ** 2 for a in x) * sum((b - my) ** 2 for b in y)) ** 0.5
    return round(num / den, 3) if den else None


def _despine(ax, keep=("left", "bottom")):
    for side in ("top", "right", "left", "bottom"):
        ax.spines[side].set_visible(side in keep)


def _grid(ax, axis="y"):
    ax.grid(True, axis=axis, color=GRID, linewidth=0.5)
    ax.set_axisbelow(True)


def _r(x, n=2):
    return None if x is None else round(x, n)


# ------------------------------------------------------------------ metrics
def compute(rows: dict) -> dict:
    px = {p["date"]: p["close"] for p in rows["prices"]}
    M: dict = {}

    # ---------------- the v2 record: latest run per day ----------------
    v2_all = [r for r in rows["crowd_runs"] if r["population_id"] == V2]
    L = latest_per_day(v2_all)
    keep = {r["run_id"] for r in L}
    PD = [p for p in rows["persona_days"] if p["run_id"] in keep]
    days = [r["simulation_date"] for r in L]
    M["record"] = {
        "rows_stored": len(v2_all), "days": len(L), "first": days[0], "last": days[-1],
        "modes": dict(Counter(r["mode"] for r in L)),
        "superseded": sorted(r["simulation_date"] + " " + r["generated_at"][11:16] + " " + r["mode"]
                             for r in v2_all if r["run_id"] not in keep),
        "persona_days": len(PD), "fallbacks": sum(p["is_fallback"] for p in PD),
        "intraday_priced_days": sum(1 for r in L if r["generated_at"][:10] == r["simulation_date"]),
        "cost_scored_usd": _r(sum(r["cost_usd"] for r in L), 3),
        "cost_all_rows_usd": _r(sum(r["cost_usd"] for r in v2_all), 3),
        "persona_cost_usd": _r(sum(p["cost_usd"] for p in PD), 3),
        "tokens_in_mean": round(st.mean(p["tokens_in"] for p in PD)),
        "tokens_out_mean": round(st.mean(p["tokens_out"] for p in PD)),
        "sections_full_days": sum(1 for r in L if len(r["payload"].get("newspaper_sections_present") or []) == 6),
    }

    # ---------------- market over the window ----------------
    closes = [px[s] for s in days]
    nxt_ret = {s: (px[_next(s)] - px[s]) / px[s] * 100 for s in days}
    daily = [(px[_next(s)] - px[s]) / px[s] * 100 for s in [_next(days[0], -1)] + days[:-1]]
    M["market"] = {
        "close_first": round(px[days[0]]), "close_last": round(px[days[-1]]),
        "move_pct": _r((px[days[-1]] / px[days[0]] - 1) * 100),
        "peak": round(max(closes)), "peak_day": days[closes.index(max(closes))],
        "daily_sigma_pct": _r(st.pstdev(daily)),
        "next_day_mix": dict(Counter(band(v) for v in nxt_ret.values())),
    }

    # ---------------- verdicts, both anchors ----------------
    def score(anchor_of):
        out = []
        for r in L:
            s = r["simulation_date"]
            a = anchor_of(r)
            real = band((px[_next(s)] - a) / a * 100)
            prev = band((px[s] - px[_next(s, -1)]) / px[_next(s, -1)] * 100)
            out.append({"day": s, "verdict": r["verdict"], "real": real, "hit": BIAS[r["verdict"]] == real,
                        "persist_hit": prev == real})
        n = len(out)
        return {
            "n": n, "hits": sum(o["hit"] for o in out),
            "always_neutral": sum(o["real"] == "NEUTRAL" for o in out),
            "always_up": sum(o["real"] == "UP" for o in out),
            "always_down": sum(o["real"] == "DOWN" for o in out),
            "persistence": sum(o["persist_hit"] for o in out),
            "directional_calls": sum(o["verdict"] != "neutral" for o in out),
            "directional_right": sum(o["hit"] for o in out if o["verdict"] != "neutral"),
            "days": out,
        }
    M["verdict_run_anchor"] = score(lambda r: r["close"])          # ai/evaluation/crowd_record.py
    M["verdict_settled_anchor"] = score(lambda r: px[r["simulation_date"]])
    M["verdict_spread"] = dict(Counter(r["verdict"] for r in L))

    # ---------------- heads and the freeze ----------------
    M["heads"] = [{"day": r["simulation_date"], "buy": r["heads_buy"], "sell": r["heads_sell"],
                   "hold": r["heads_hold"], "verdict": r["verdict"], "mode": r["mode"],
                   "flow_pct": _r(r["flow_ratio"] * 100), "activity_pct": _r(r["activity_ratio"] * 100)} for r in L]
    frozen = [r["simulation_date"] for r in L if r["heads_buy"] == 0 and r["heads_sell"] == 0]
    frozen_live = sorted({r["simulation_date"] for r in v2_all
                          if r["mode"] == "live" and r["heads_buy"] == 0 and r["heads_sell"] == 0})
    M["frozen"] = {"record_days": frozen, "n_record": len(frozen),
                   "live_runs_days": frozen_live, "n_live": len(frozen_live)}

    # ---------------- money ----------------
    first, last = {}, {}
    for p in sorted(PD, key=lambda p: p["simulation_date"]):
        first.setdefault(p["persona_code"], p)
        last[p["persona_code"]] = p
    c0, c1 = L[0]["close"], L[-1]["close"]
    agg = defaultdict(lambda: {"start": 0.0, "hold": 0.0, "end": 0.0, "btc0": 0.0, "n": 0})
    for code, p in first.items():
        sb = p["state_before"]
        start = sb["cash_usd"] + sb["btc_units"] * c0
        for k in (p["archetype"], "crowd"):
            a = agg[k]
            a["start"] += start
            a["hold"] += sb["cash_usd"] + sb["btc_units"] * c1
            a["end"] += last[code]["equity_after"]
            a["btc0"] += sb["btc_units"] * c0
            a["n"] += 1
    acts = defaultdict(Counter)
    for p in PD:
        acts[p["archetype"]][p["action"]] += 1
    M["money"] = {
        "ledger_marks": [round(c0, 2), round(c1, 2)],
        "buy_and_hold_ledger_pct": _r((c1 / c0 - 1) * 100),
        "buy_and_hold_settled_pct": M["market"]["move_pct"],
        "cohorts": {k: {"n": a["n"], "start_usd": round(a["start"]), "btc_share0": _r(a["btc0"] / a["start"], 3),
                        "do_nothing_pct": _r((a["hold"] / a["start"] - 1) * 100),
                        "actual_pct": _r((a["end"] / a["start"] - 1) * 100),
                        "diff_pp": _r((a["end"] - a["hold"]) / a["start"] * 100),
                        "actions": dict(acts[k]) if k != "crowd" else None}
                    for k, a in agg.items()},
        "mm_equity_end_usd": round(L[-1]["mm_equity_usd"]),
        "mm_fees_usd": round(L[-1]["mm_fee_income_usd"]),
        "mm_inventory_min_btc": _r(min(r["mm_inventory_btc"] for r in L)),
        "trap_side": dict(Counter(r["trap_side"] for r in L)),
    }

    # ---------------- echo, not forecast ----------------
    act = [r["activity_ratio"] for r in L]
    same = [abs(r["payload"]["market"]["price_change_24h_pct"]) for r in L]
    nxt_abs = [abs((px[_next(r["simulation_date"])] - r["close"]) / r["close"] * 100) for r in L]
    flow = [r["flow_ratio"] for r in L]
    nxt_signed = [(px[_next(r["simulation_date"])] - r["close"]) / r["close"] * 100 for r in L]
    hold_share = [r["heads_hold"] / r["n_personas"] for r in L]
    M["echo"] = {"n": len(L), "activity_vs_same_day_abs": corr(act, same),
                 "activity_vs_next_day_abs": corr(act, nxt_abs),
                 "flow_vs_next_day": corr(flow, nxt_signed),
                 "hold_share_vs_next_day_abs": corr(hold_share, nxt_abs),
                 "points": [[_r(a * 100), _r(s), _r(n)] for a, s, n in zip(act, same, nxt_abs)]}

    # ---------------- six behaviours, not thirty-six ----------------
    coh = defaultdict(list)
    for p in PD:
        coh[(p["simulation_date"], p["archetype"])].append(p)
    multi = {k: ps for k, ps in coh.items() if len(ps) > 1}
    unan = sum(len({p["decision"]["action"] for p in ps}) == 1 for ps in multi.values())
    unan_trig = sum(len({p["trigger"] for p in ps}) == 1 for ps in multi.values())
    acting = {k: ps for k, ps in multi.items() if any(p["decision"]["action"] != "HOLD" for p in ps)}
    splits = []
    for (s, a), ps in sorted(multi.items()):
        c = Counter((p["decision"]["action"], p["trigger"]) for p in ps)
        if len({p["decision"]["action"] for p in ps}) > 1:
            splits.append({"day": s, "cohort": a, "split": {f"{x}/{t}": n for (x, t), n in c.items()}})
    unfilled = [{"day": p["simulation_date"], "code": p["persona_code"], "cash_before": _r(p["state_before"]["cash_usd"])}
                for p in PD if p["decision"]["action"] != p["action"]]
    M["unanimity"] = {"cohort_days": len(multi), "unanimous_action": unan, "unanimous_trigger": unan_trig,
                      "acting_cohort_days": len(acting),
                      "acting_unanimous": sum(len({p["decision"]["action"] for p in ps}) == 1 for ps in acting.values()),
                      "splits": splits, "unfilled_buys": unfilled}

    # journals: content-word Jaccard within a cohort-day vs across days, and the backstory
    stop = set("the a an and or of to in on at for with my me i is am are was be it this that today no not "
               "but so as by from have has had any all than then into out up down still only just its".split())
    words = lambda t: {w for w in re.findall(r"[a-z]+", (t or "").lower()) if len(w) > 3 and w not in stop}
    jac = lambda a, b: len(a & b) / len(a | b) if a | b else 0.0
    by_cd = defaultdict(list)
    for p in PD:
        if p["decision"].get("journal"):
            by_cd[(p["simulation_date"], p["archetype"])].append(words(p["decision"]["journal"]))
    same_day = [jac(a, b) for ws in by_cd.values() for a, b in itertools.combinations(ws, 2)]
    per_arch = defaultdict(dict)
    for (s, a), ws in by_cd.items():
        per_arch[a][s] = ws
    cross_day = [jac(x, y) for dd in per_arch.values() for s1, s2 in itertools.combinations(sorted(dd), 2)
                 for x in dd[s1][:3] for y in dd[s2][:3]]
    personas_v2 = {p["persona_code"]: p for p in rows["personas"] if p["population_id"] == V2}
    with_journal = [p for p in PD if p["decision"].get("journal")]
    backstory_hits = sum(bool(words((personas_v2[p["persona_code"]]["traits"] or {}).get("backstory", ""))
                              & words(p["decision"]["journal"])) for p in with_journal)
    M["journals"] = {"jaccard_same_cohort_day": _r(st.mean(same_day), 3), "n_same": len(same_day),
                     "jaccard_same_cohort_other_day": _r(st.mean(cross_day), 3), "n_cross": len(cross_day),
                     "share_with_backstory_word": _r(backstory_hits / len(with_journal), 3),
                     "n_journals": len(with_journal), "backstory_hits": backstory_hits}

    # the model is not a variable: decision shares per archetype x model
    am = defaultdict(Counter)
    for p in PD:
        if not p["is_fallback"]:
            am[(p["archetype"], p["model"].split(":")[-1].split("/")[-1])][p["decision"]["action"]] += 1
    M["models"] = {f"{a}|{m}": {"n": sum(c.values()), **{x: _r(c[x] / sum(c.values()), 3) for x in ("BUY", "SELL", "HOLD")}}
                   for (a, m), c in sorted(am.items())}
    mm_all = defaultdict(Counter)
    for p in PD:
        mm_all[p["model"].split(":")[-1].split("/")[-1]][p["action"]] += 1
    M["models_overall"] = {m: {x: _r(c[x] / sum(c.values()), 3) for x in ("BUY", "SELL", "HOLD")} | {"n": sum(c.values())}
                           for m, c in mm_all.items()}

    # sizes against the prompt's range and worked example (prompt text in force in the window)
    SIZE_SPEC = {   # (archetype, trigger): (range lo, hi, worked example or None, label)
        ("cautious_investor", "risk_alarm_trim"): (10, 20, 15, "cautious · risk_alarm_trim"),
        ("methodical_investor", "overbought_trim"): (10, 30, 20, "methodical · overbought_trim"),
        ("cautious_investor", "calm_macro_add"): (5, 10, 6, "cautious · calm_macro_add"),
        ("methodical_investor", "pullback_in_uptrend"): (5, 10, None, "methodical · pullback_in_uptrend"),
        ("fomo_trader", "momentum_chase"): (40, 90, 75, "FOMO · momentum_chase"),
        ("speculator", "breakout"): (40, 80, 70, "speculator · breakout"),
        ("panic_seller", "headline_shock"): (60, 100, None, "panic · headline_shock"),
        ("speculator", "take_profit"): (50, 100, None, "speculator · take_profit"),
        ("fomo_trader", "take_profit"): (20, 50, 30, "FOMO · take_profit"),
        ("whale_accumulator", "distribute_into_euphoria"): (5, 15, 10, "whale · distribute"),
    }
    sizes = defaultdict(list)
    for p in PD:
        if p["decision"]["action"] != "HOLD" and not p["is_fallback"]:
            sizes[(p["archetype"], p["trigger"])].append(p["decision"].get("size_pct"))
    M["sizes"] = {spec[3]: {"range": [spec[0], spec[1]], "example": spec[2], "n": len(sizes[k]),
                            "values": dict(Counter(sizes[k])),
                            "at_example": sum(v == spec[2] for v in sizes[k]) if spec[2] is not None else None,
                            "distinct": len(set(sizes[k]))}
                  for k, spec in SIZE_SPEC.items()}
    M["triggers_fired"] = {f"{a}|{t}": n for (a, t), n in
                           Counter((p["archetype"], p["trigger"]) for p in PD if p["decision"]["action"] != "HOLD").items()}

    # FOMO: cash, BTC share, decisions vs fills
    fomo = []
    for r in L:
        f = [p for p in PD if p["run_id"] == r["run_id"] and p["archetype"] == "fomo_trader"]
        eq = sum(p["equity_after"] for p in f)
        cash = sum(p["cash_after"] for p in f)
        fomo.append({"day": r["simulation_date"], "cash_before": _r(sum(p["state_before"]["cash_usd"] for p in f)),
                     "cash_after": _r(cash), "btc_share": _r((eq - cash) / eq, 4),
                     "decided_buy": sum(p["decision"]["action"] == "BUY" for p in f),
                     "filled_buy": sum(p["action"] == "BUY" for p in f),
                     "sell": sum(p["action"] == "SELL" for p in f)})
    M["fomo"] = fomo

    # ---------------- the agency audit ----------------
    aud = {a["run_id"]: a for a in rows["audits"]}
    pd_by = {(p["run_id"], p["persona_code"]): p for p in PD}
    per_day, text_trades, text_in_play = [], [], 0
    n_match = n_eval = 0
    for r in L:
        a = aud[r["run_id"]]
        n_match += a["n_match"]
        n_eval += a["n_evaluated"]
        inplay = [x for x in a["details"] if x.get("alt_action") is not None]
        text_in_play += len(inplay)
        driven = [x for x in inplay if x["llm_action"] != x["rule_action"]]
        net = r["net_flow_usd"]
        for x in driven:
            p = pd_by[(r["run_id"], x["persona_code"])]
            net -= p["order_usd"]                      # signed: SELL is negative
            text_trades.append({"day": r["simulation_date"], "code": x["persona_code"], "trigger": x["llm_trigger"],
                                "usd": round(p["order_usd"]), "reads": "retail chatter" if x["llm_trigger"] == "fade_retail" else "newspaper"})
        eq = r["crowd_equity_usd"]
        v_rule = "bullish" if net / eq > 0.01 else "bearish" if net / eq < -0.01 else "neutral"
        per_day.append({"day": r["simulation_date"], "rule_version": a["rule_version"], "match": a["n_match"],
                        "evaluated": a["n_evaluated"], "text_in_play": len(inplay),
                        "flow_pct": _r(r["net_flow_usd"] / eq * 100), "flow_without_text_pct": _r(net / eq * 100),
                        "verdict": r["verdict"], "verdict_without_text": v_rule,
                        "can_buy": a["n_can_buy"], "cash_share": a["cash_share"]})
    all_runs_match = sum(aud[r["run_id"]]["n_match"] for r in v2_all if r["run_id"] in aud)
    all_runs_eval = sum(aud[r["run_id"]]["n_evaluated"] for r in v2_all if r["run_id"] in aud)
    M["audit"] = {"match": n_match, "evaluated": n_eval, "all_rows_match": all_runs_match,
                  "all_rows_evaluated": all_runs_eval, "text_in_play": text_in_play,
                  "text_driven_trades": text_trades,
                  "paper_driven_trades": sum(t["reads"] == "newspaper" for t in text_trades),
                  "verdicts_changed_without_text": [d["day"] for d in per_day if d["verdict"] != d["verdict_without_text"]],
                  "per_day": per_day}

    # ---------------- the bridge window: the old six-archetype chain ----------------
    S = latest_per_day([r for r in rows["simulation_runs"] if BRIDGE[0] <= r["simulation_date"] <= BRIDGE[1]])

    def score_old(k: int, field: str):
        out = []
        for r in S:
            s = r["simulation_date"]
            if _next(s, k) not in px or s not in px:
                continue
            real = band((px[_next(s, k)] - px[s]) / px[s] * 100)
            prev_day = _next(s, -1)
            prev = band((px[s] - px[prev_day]) / px[prev_day] * 100) if prev_day in px else None
            out.append((r, real, prev))
        return {"n": len(out), "hits": sum(BIAS[r[field]] == re for r, re, _ in out),
                "always_neutral": sum(re == "NEUTRAL" for _, re, _ in out),
                "always_up": sum(re == "UP" for _, re, _ in out),
                "persistence": sum(pv == re for _, re, pv in out),
                "conf_ge_06": sum(r["final_confidence"] >= 0.6 for r, _, _ in out),
                "conf_ge_06_hits": sum(BIAS[r[field]] == re for r, re, _ in out if r["final_confidence"] >= 0.6)}
    arch = defaultdict(Counter)
    for r in S:
        for dd in r["payload"]["market_pressure"]["decisions"]:
            arch[dd["personality_type"]][dd["action"]] += 1
    bclose = [px[r["simulation_date"]] for r in S if r["simulation_date"] in px]
    bridge_px = {k: v for k, v in px.items() if BRIDGE[0] <= k <= BRIDGE[1]}
    M["bridge"] = {
        "runs": len(S), "first": S[0]["simulation_date"], "last": S[-1]["simulation_date"],
        "short_1d": score_old(1, "final_short_term_bias"), "medium_7d": score_old(7, "final_medium_term_bias"),
        "short_spread": dict(Counter(r["final_short_term_bias"] for r in S)),
        "medium_spread": dict(Counter(r["final_medium_term_bias"] for r in S)),
        "template_pairs": dict(Counter(f'{r["final_short_term_bias"]}/{r["final_medium_term_bias"]}' for r in S)),
        "mm_short_and_bear_trap": sum(1 for r in S if r["payload"]["market_maker"].get("crowded_side") == "short"
                                      and r["payload"]["game_theory"].get("trap_type") == "bear_trap"),
        "archetypes": {a: dict(c) for a, c in arch.items()},
        "buys": sum(c["BUY"] for c in arch.values()), "decisions": sum(sum(c.values()) for c in arch.values()),
        "price_first": round(bridge_px[min(bridge_px)]), "price_last": round(bridge_px[max(bridge_px)]),
        "price_peak": round(max(bridge_px.values())),
        "peak_day": max(bridge_px, key=bridge_px.get),
        "move_pct": _r((bridge_px[max(bridge_px)] / bridge_px[min(bridge_px)] - 1) * 100),
        "papers_4_of_6": sum(1 for n in rows["newspapers"] if BRIDGE[0] <= n["date"] <= BRIDGE[1] and n["sources_ok"] == 4),
        "papers": sum(1 for n in rows["newspapers"] if BRIDGE[0] <= n["date"] <= BRIDGE[1]),
    }

    # ---------------- v3, first live days (descriptive only) ----------------
    V = latest_per_day([r for r in rows["crowd_runs"] if r["population_id"] == V3])
    vkeep = {r["run_id"] for r in V}
    VP = [p for p in rows["persona_days"] if p["run_id"] in vkeep]
    judged = [p for p in VP if p["order_source"] == "decision"]
    vcoh = defaultdict(list)
    for p in judged:
        vcoh[(p["simulation_date"], p["archetype"])].append(p)
    vmulti = [ps for ps in vcoh.values() if len(ps) > 1]
    vaud = [aud[r["run_id"]] for r in V if r["run_id"] in aud]
    vm = defaultdict(Counter)
    for p in judged:
        if not p["is_fallback"]:
            vm[p["model"].split(":")[-1].split("/")[-1]][p["decision"]["action"]] += 1
    M["v3"] = {
        "days": [r["simulation_date"] for r in V],
        "heads": [{"day": r["simulation_date"], "buy": r["heads_buy"], "sell": r["heads_sell"], "hold": r["heads_hold"],
                   "asleep": r["heads_asleep"], "reflex": r["n_reflex_orders"], "belief": _r(r["belief_balance"]),
                   "verdict": r["verdict"], "cost": _r(r["cost_usd"], 3)} for r in V],
        "persona_days": len(VP), "order_source": dict(Counter(p["order_source"] for p in VP)),
        "grounding_ok": sum(bool(p["grounding_ok"]) for p in judged), "judged": len(judged),
        "read": dict(Counter(p["read"] or "none" for p in judged)),
        "read_vs_action": {f"{a}->{b}": n for (a, b), n in
                           Counter((p["read"] or "none", p["decision"]["action"]) for p in judged).items()},
        "cohort_unanimous": sum(len({p["decision"]["action"] for p in ps}) == 1 for ps in vmulti),
        "cohort_days": len(vmulti),
        "rule_match": sum(a["n_match"] for a in vaud), "rule_evaluated": sum(a["n_evaluated"] for a in vaud),
        "tool_rows": sum(1 for p in VP if (p["n_tool_calls"] or 0) > 0),
        "fallbacks": sum(p["is_fallback"] for p in VP),
        "models": {m: {x: _r(c[x] / sum(c.values()), 2) for x in ("BUY", "SELL", "HOLD")} | {"n": sum(c.values())}
                   for m, c in vm.items()},
        "cost_per_day": _r(st.mean(r["cost_usd"] for r in V), 3),
    }
    return M


# ------------------------------------------------------------------ figures
def fig_window(M: dict, px: dict) -> None:
    """BTC over the window with the verdict, and the day's heads under it."""
    days = [h["day"] for h in M["heads"]]
    dts = [_d(s) for s in days]
    line_days = [_next(days[0], -1)] + days + [_next(days[-1])]
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(FULL_W, 3.1), sharex=True,
                                   gridspec_kw={"height_ratios": [1.6, 1.25], "hspace": 0.1})
    ax1.plot([_d(s) for s in line_days], [px[s] for s in line_days], color=INK2, linewidth=1.2, zorder=2)
    glyph = {"bullish": ("^", BLUE), "bearish": ("v", RED), "neutral": ("o", NEUTRAL)}
    for s, h in zip(days, M["heads"]):
        m, c = glyph[h["verdict"]]
        ax1.scatter([_d(s)], [px[s]], marker=m, s=26, color=c, edgecolors="white", linewidths=0.6, zorder=3)
    ax1.set_ylabel("BTC close (USDT)")
    _despine(ax1)
    _grid(ax1)
    handles = [plt.Line2D([], [], marker=glyph[v][0], color=glyph[v][1], linestyle="none", markersize=5,
                          label=f"verdict {v}") for v in ("bullish", "bearish", "neutral")]
    ax1.legend(handles=handles, frameon=False, fontsize=6.6, loc="lower right", ncols=3, handletextpad=0.2)

    buy = np.array([h["buy"] for h in M["heads"]])
    sell = np.array([h["sell"] for h in M["heads"]])
    hold = np.array([h["hold"] for h in M["heads"]])
    kw = dict(width=0.72, edgecolor="white", linewidth=0.6)
    ax2.bar(dts, buy, color=BLUE, label="BUY", **kw)
    ax2.bar(dts, sell, bottom=buy, color=RED, label="SELL", **kw)
    ax2.bar(dts, hold, bottom=buy + sell, color=NEUTRAL, label="HOLD", **kw)
    for dt, h in zip(dts, M["heads"]):
        if h["buy"] == 0 and h["sell"] == 0:
            ax2.annotate("0/0/36", xy=(dt, 18), ha="center", va="center", rotation=90, fontsize=6, color=INK2)
        if h["mode"] == "replay":
            ax2.annotate("R", xy=(dt, 37.2), ha="center", va="bottom", fontsize=6, color=INK2)
    ax2.set_ylim(0, 40)
    ax2.set_yticks([0, 12, 24, 36])
    ax2.set_ylabel("heads (of 36)")
    ax2.legend(frameon=False, fontsize=6.6, loc="center left", bbox_to_anchor=(1.005, 0.5), handlelength=1.0)
    _despine(ax2)
    ax2.xaxis.set_major_locator(mdates.DayLocator(interval=2))
    ax2.xaxis.set_major_formatter(mdates.DateFormatter("%b %d"))
    fig.savefig(OUT / "fig1_window.svg", bbox_inches="tight")
    plt.close(fig)


def fig_hitrates(M: dict) -> None:
    b = M["bridge"]["short_1d"]
    v = M["verdict_settled_anchor"]
    panels = [
        (f"v1 chain, bridge window · 1 day (n={b['n']})",
         [("always-NEUTRAL", b["always_neutral"]), ("always-UP", b["always_up"]),
          ("persistence", b["persistence"]), ("simulation", b["hits"])], b["n"]),
        (f"v2 ledgered crowd · 1 day (n={v['n']})",
         [("always-NEUTRAL", v["always_neutral"]), ("always-UP", v["always_up"]),
          ("persistence", v["persistence"]), ("simulation", v["hits"])], v["n"]),
    ]
    fig, axes = plt.subplots(1, 2, figsize=(FULL_W, 1.75))
    for ax, (title, data, n) in zip(axes, panels):
        data = sorted(((k, h / n * 100, h) for k, h in data), key=lambda t: t[1])
        names = [d[0] for d in data]
        bars = ax.barh(names, [d[1] for d in data], height=0.62,
                       color=[BLUE if k == "simulation" else NEUTRAL for k in names])
        for bar, (_, pct, h) in zip(bars, data):
            ax.annotate(f"{pct:.1f}%  ({h}/{n})", xy=(pct + 1.2, bar.get_y() + bar.get_height() / 2),
                        va="center", fontsize=6.8, color=INK2)
        ax.axvline(100 / 3, color=MUTED, linewidth=0.6, linestyle=(0, (3, 2)))
        ax.set_xlim(0, 85)
        ax.set_title(title, fontsize=7.5, color=INK, loc="left")
        _despine(ax)
        _grid(ax, axis="x")
        ax.tick_params(axis="y", length=0)
    fig.tight_layout(w_pad=2.0)
    fig.savefig(OUT / "fig2_hitrates.svg", bbox_inches="tight")
    plt.close(fig)


def fig_models(M: dict) -> None:
    """Decision shares per model inside three cohorts."""
    order = [("cautious_investor", "cautious"), ("methodical_investor", "methodical"), ("fomo_trader", "FOMO")]
    models = ["gpt-5-mini", "gpt-5-nano", "gpt-oss-120b", "gpt-oss-20b"]
    labels, buy, sell, hold = [], [], [], []
    for arch, short in order:
        for m in models:
            k = f"{arch}|{m}"
            if k not in M["models"]:
                continue
            e = M["models"][k]
            labels.append(f"{short} · {m}  (n={e['n']})")
            buy.append(e["BUY"] * 100)
            sell.append(e["SELL"] * 100)
            hold.append(e["HOLD"] * 100)
    labels, buy, sell, hold = labels[::-1], np.array(buy[::-1]), np.array(sell[::-1]), np.array(hold[::-1])
    fig, ax = plt.subplots(figsize=(COL_W, 2.55))
    kw = dict(height=0.66, edgecolor="white", linewidth=0.8)
    ax.barh(labels, buy, color=BLUE, label="BUY", **kw)
    ax.barh(labels, sell, left=buy, color=RED, label="SELL", **kw)
    ax.barh(labels, hold, left=buy + sell, color=NEUTRAL, label="HOLD", **kw)
    for i, (b_, s_, h_) in enumerate(zip(buy, sell, hold)):
        if b_ >= 9:
            ax.annotate(f"{b_:.0f}", xy=(b_ / 2, i), ha="center", va="center", fontsize=6, color="white")
        if s_ >= 9:
            ax.annotate(f"{s_:.0f}", xy=(b_ + s_ / 2, i), ha="center", va="center", fontsize=6, color="white")
        ax.annotate(f"{h_:.0f}", xy=(b_ + s_ + h_ / 2, i), ha="center", va="center", fontsize=6, color=INK2)
    for y in (3.5, 7.5):
        ax.axhline(y, color=INK2, linewidth=0.4)
    ax.set_xlim(0, 100)
    ax.set_xlabel("share of the model's decisions in the cohort (%)")
    ax.legend(frameon=False, fontsize=6.6, ncols=3, loc="upper center", bbox_to_anchor=(0.4, 1.12))
    _despine(ax, keep=("bottom",))
    ax.tick_params(axis="y", length=0, labelsize=6.2)
    fig.savefig(OUT / "fig3_models.svg", bbox_inches="tight")
    plt.close(fig)


def fig_sizes(M: dict) -> None:
    rows = [(k, v) for k, v in M["sizes"].items() if v["n"] >= 2][::-1]
    fig, ax = plt.subplots(figsize=(COL_W, 2.45))
    rng = np.random.default_rng(7)
    for i, (label, v) in enumerate(rows):
        lo, hi = v["range"]
        ax.add_patch(plt.Rectangle((lo, i - 0.32), hi - lo, 0.64, color=GRID, zorder=1, linewidth=0))
        vals = [float(x) for x, n in v["values"].items() for _ in range(n)]
        ys = i + rng.uniform(-0.22, 0.22, len(vals))
        ax.scatter(vals, ys, s=9, color=BLUE, alpha=0.75, linewidths=0, zorder=3)
        if v["example"] is not None:
            ax.plot([v["example"]] * 2, [i - 0.38, i + 0.38], color=INK, linewidth=1.1, zorder=4)
        if v["example"] is not None:
            tag = f"{v['at_example']}/{v['n']} at example"
        else:
            tag = f"no example · {v['distinct']} value{'s' if v['distinct'] > 1 else ''}"
        ax.annotate(tag, xy=(103, i), va="center", fontsize=6.3, color=INK2)
    ax.set_yticks(range(len(rows)), [r[0] for r in rows], fontsize=6.6)
    ax.set_xlim(0, 150)
    ax.set_xticks([0, 20, 40, 60, 80, 100])
    ax.spines["bottom"].set_bounds(0, 100)
    ax.set_xlabel("size_pct the model wrote (gray: prompt range · black: worked example)")
    _despine(ax, keep=("bottom",))
    ax.tick_params(axis="y", length=0)
    _grid(ax, axis="x")
    fig.savefig(OUT / "fig4_sizes.svg", bbox_inches="tight")
    plt.close(fig)


def fig_fomo(M: dict) -> None:
    f = M["fomo"]
    dts = [_d(x["day"]) for x in f]
    cash = [max(x["cash_after"], 1.0) for x in f]
    fig, ax = plt.subplots(figsize=(COL_W, 1.85))
    ax.bar(dts, cash, color=ORANGE, width=0.7, label="cohort cash after the day")
    ax.set_yscale("log")
    ax.axhline(MIN_ORDER_USD * 9, color=MUTED, linewidth=0.6, linestyle=(0, (3, 2)))
    ax.set_ylabel("cohort cash, USD (log)")
    ax.set_ylim(10, 2e7)
    ax2 = ax.twinx()
    ax2.plot(dts, [x["btc_share"] * 100 for x in f], color=BLUE, linewidth=1.3, marker="o", markersize=2.5)
    ax2.set_ylim(0, 105)
    ax2.set_ylabel("BTC share of cohort equity (%)", color=BLUE)
    ax2.tick_params(axis="y", colors=BLUE)
    for side in ("top",):
        ax.spines[side].set_visible(False)
        ax2.spines[side].set_visible(False)
    ax.annotate(f"${f[0]['cash_after']:,.0f}", xy=(dts[0], f[0]["cash_after"] * 1.5), ha="left", va="bottom",
                fontsize=6.4, color=INK2)
    low = min(f, key=lambda x: x["cash_after"])
    ax.annotate(f"${low['cash_after']:,.0f}", xy=(_d(low["day"]), max(low["cash_after"], 1) * 1.5), ha="center",
                va="bottom", fontsize=6.4, color=INK2)
    ax.xaxis.set_major_locator(mdates.DayLocator(interval=4))
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%b %d"))
    fig.savefig(OUT / "fig5_fomo.svg", bbox_inches="tight")
    plt.close(fig)


def fig_cohorts(M: dict) -> None:
    names = {"whale_accumulator": "whale (1)", "methodical_investor": "methodical (7)", "fomo_trader": "FOMO (9)",
             "speculator": "speculator (5)", "panic_seller": "panic (3)", "cautious_investor": "cautious (11)",
             "crowd": "whole crowd (36)"}
    c = M["money"]["cohorts"]
    order = sorted([k for k in c if k != "crowd"], key=lambda k: c[k]["btc_share0"]) + ["crowd"]
    fig, ax = plt.subplots(figsize=(COL_W, 2.1))
    for i, k in enumerate(order):
        dn, ac = c[k]["do_nothing_pct"], c[k]["actual_pct"]
        ax.plot([dn, ac], [i, i], color=MUTED, linewidth=1.0, zorder=1)
        ax.scatter([dn], [i], s=18, facecolors="white", edgecolors=INK2, linewidths=1.0, zorder=2)
        ax.scatter([ac], [i], s=20, color=BLUE if ac >= dn else RED, zorder=3)
        ax.annotate(f"{ac - dn:+.2f} pp", xy=(max(dn, ac) + 0.35, i), va="center", fontsize=6.2, color=INK2)
    bah = M["money"]["buy_and_hold_ledger_pct"]
    ax.axvline(bah, color=ORANGE, linewidth=0.8, linestyle=(0, (3, 2)))
    ax.annotate("all BTC", xy=(bah - 0.2, len(order) - 0.75), ha="right", va="center", fontsize=6.2, color=ORANGE)
    ax.set_ylim(-0.6, len(order) - 0.4)
    ax.set_yticks(range(len(order)), [f"{names[k]} · {c[k]['btc_share0'] * 100:.0f}% BTC" for k in order], fontsize=6.2)
    ax.set_xlim(0, 12.5)
    ax.set_xlabel("return over the window (%)")
    ax.legend(handles=[
        plt.Line2D([], [], marker="o", linestyle="none", markerfacecolor="white", markeredgecolor=INK2,
                   markersize=4.5, label="starting mix held"),
        plt.Line2D([], [], marker="o", linestyle="none", color=BLUE, markersize=4.5, label="what the ledger did"),
    ], frameon=False, fontsize=6.2, loc="center right", handletextpad=0.2)
    _despine(ax, keep=("bottom",))
    _grid(ax, axis="x")
    ax.tick_params(axis="y", length=0)
    fig.savefig(OUT / "fig6_cohorts.svg", bbox_inches="tight")
    plt.close(fig)


def fig_echo(M: dict) -> None:
    pts = np.array(M["echo"]["points"], dtype=float)
    fig, axes = plt.subplots(1, 2, figsize=(COL_W, 1.6), sharey=True)
    for ax, col, title, r in (
        (axes[0], 1, "same day |24h move|", M["echo"]["activity_vs_same_day_abs"]),
        (axes[1], 2, "next day |move|", M["echo"]["activity_vs_next_day_abs"]),
    ):
        ax.scatter(pts[:, col], pts[:, 0], s=12, color=BLUE, alpha=0.8, linewidths=0)
        ax.set_xlabel(f"{title} (%)", fontsize=6.6)
        ax.annotate(f"r = {r:+.2f}", xy=(0.55, 0.92), xycoords="axes fraction", ha="center", fontsize=6.8, color=INK2)
        _despine(ax)
        _grid(ax, axis="both")
    axes[0].set_ylabel("gross flow / equity (%)", fontsize=6.6)
    fig.tight_layout(w_pad=1.0)
    fig.savefig(OUT / "fig7_echo.svg", bbox_inches="tight")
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
    px = {p["date"]: p["close"] for p in rows["prices"]}
    (OUT / "metrics.json").write_text(json.dumps(M, indent=1, ensure_ascii=False), encoding="utf-8")
    fig_window(M, px)
    fig_hitrates(M)
    fig_models(M)
    fig_sizes(M)
    fig_fomo(M)
    fig_cohorts(M)
    fig_echo(M)
    print(f"record {M['record']['first']}..{M['record']['last']}  days={M['record']['days']}  "
          f"audit {M['audit']['match']}/{M['audit']['evaluated']}  wrote metrics.json + 7 figures to {OUT}")


if __name__ == "__main__":
    main()
