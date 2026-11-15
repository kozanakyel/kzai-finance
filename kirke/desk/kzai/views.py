"""What the desk's agents read of a KZAI answer: temperaments, never one person.

Each view is a whitelist over the API's JSON. A persona code becomes its temperament, texts
are scrubbed of codes, and the per-person journal, reading note, quoted evidence, life story
and belief notes do not travel. The full answer stays in ``kzai_days`` for the arithmetic.
"""
from __future__ import annotations

from collections import Counter, defaultdict
from typing import Any

from desk.kzai.temperaments import scrub, temperament_of

_CROWD_KEYS = ("n_personas", "heads_buy", "heads_sell", "heads_hold", "heads_asleep", "buy_usd", "sell_usd",
               "net_flow_usd", "gross_flow_usd", "crowd_equity_usd", "flow_ratio", "activity_ratio",
               "headcount_herding", "capital_herding", "crowd_implied_move_pct", "n_reflex_orders",
               "deposits_usd", "trap_side", "pent_up_buy_usd", "pent_up_sell_usd")
_NOTE_KEYS = ("crowd_read", "what_changed", "watch_tomorrow", "game_theory_read", "market_maker_read", "crowd_memory")


def _scrub_deep(value: Any) -> Any:
    if isinstance(value, str):
        return scrub(value)
    if isinstance(value, list):
        return [_scrub_deep(v) for v in value]
    if isinstance(value, dict):
        return {k: _scrub_deep(v) for k, v in value.items()}
    return value


def _flows(rows: list[dict] | None, key: str) -> list[dict]:
    return [{"temperament" if key == "archetype" else key: r.get(key), **{k: r.get(k) for k in
            ("n", "buys", "sells", "holds", "buy_usd", "sell_usd", "net_usd")}} for r in rows or []]


def run_view(run: dict[str, Any]) -> dict[str, Any]:
    """The day's verdict inputs, what the crowd said (belief counts) and did (heads, dollars)."""
    payload = run.get("payload") or {}
    belief = payload.get("belief") or {}
    return {
        "date": run.get("simulation_date"), "population": run.get("population_id"), "mode": run.get("mode"),
        "generated_at": run.get("generated_at"), "close": run.get("close"),
        "verdict": run.get("verdict"), "verdict_margin": run.get("verdict_margin"),
        "did": {k: run.get(k) for k in _CROWD_KEYS},
        "said": {k: belief.get(k) for k in ("heads_bearish", "heads_bullish", "heads_unclear", "heads_no_read",
                                            "belief_balance")},
        "market": payload.get("market"), "sentiment": payload.get("sentiment"),
        "analyst_note": _scrub_deep({k: (payload.get("narrative") or {}).get(k) for k in _NOTE_KEYS}),
        "flows_by_temperament": _flows(payload.get("cohort_flows"), "archetype"),
        "flows_by_subtype": _flows(payload.get("subtype_cohort_flows"), "subtype"),
        "forced_flows_at_shocks": run.get("forced_flows"),
        "standing_orders_filled": [{"temperament": temperament_of(f.get("code")), "order": f.get("name"),
                                    "side": f.get("side"), "usd": f.get("usd")} for f in payload.get("reflex_fills") or []],
        "newspaper_sections_present": payload.get("newspaper_sections_present"),
    }


def latest_view(raw: dict[str, Any]) -> dict[str, Any]:
    return {**run_view(raw["run"]), "verdict_line": raw.get("verdict_line"), "n_days_stored": raw.get("n_days_stored")}


def day_view(raw: dict[str, Any]) -> dict[str, Any]:
    """One day in full: the run, the market and sentiment the crowd saw, and each person's
    decision as an anonymous row under their temperament."""
    view = run_view(raw["run"])
    view["market"] = raw.get("market") or view["market"]
    view["sentiment"] = raw.get("sentiment") or view["sentiment"]
    view["analyst_note"] = _scrub_deep({k: (raw.get("narrative") or {}).get(k) for k in _NOTE_KEYS})
    view["decisions"] = [
        {"temperament": p.get("archetype"), "action": p.get("action"), "order_usd": p.get("order_usd"),
         "read": p.get("read"), "conviction": p.get("conviction"), "mood": p.get("mood"),
         "asleep": p.get("asleep"), "order_source": p.get("order_source"), "pnl_pct": p.get("pnl_pct")}
        for p in raw.get("people") or []
    ]
    return view


def story_view(raw: dict[str, Any]) -> dict[str, Any]:
    """The day's patterns from the ledger: who chased the green candle, who sold the red one,
    who copied whom, which stops fired. Named by temperament."""
    story = raw.get("story") or {}
    tags = [{"temperament": t.get("archetype") or temperament_of(t.get("code")), "pattern": t.get("pattern"),
             "side": t.get("side"), "usd": t.get("usd"), "price": t.get("price"),
             "copied_temperament": temperament_of(t.get("leader")), "bought_price": t.get("bought_price"),
             "bought_usd": t.get("bought_usd"), "loss_pct": t.get("loss_pct")} for t in story.get("tags") or []]
    copied = story.get("copied") or {}
    pairs = Counter((temperament_of(follower), temperament_of(leader if isinstance(leader, str) else None))
                    for follower, leader in copied.items()) if isinstance(copied, dict) else Counter()
    return {"date": story.get("date") or raw.get("date"), "previous_date": story.get("previous_date"),
            "move_pct": story.get("move_pct"), "candle_pct": story.get("candle_pct"),
            "counts": story.get("counts"), "tags": tags,
            "copied": [{"follower": f, "leader": l, "n": n} for (f, l), n in pairs.items()]}


def messages_view(raw: dict[str, Any]) -> dict[str, Any]:
    return {"date": raw.get("date"), "messages": [
        {"round": m.get("round"), "kind": m.get("kind"), "from": temperament_of(m.get("from")),
         "to": temperament_of(m.get("to")) if temperament_of(m.get("to")) else (scrub(m.get("to")) if m.get("to") else None),
         "text": scrub(m.get("text")), "grounded": m.get("grounded")} for m in raw.get("messages") or []]}


def tool_calls_view(raw: dict[str, Any]) -> dict[str, Any]:
    return {"date": raw.get("date"), "tool_calls": [
        {"temperament": temperament_of(c.get("code")), "tool": c.get("tool"), "arguments": c.get("arguments"),
         "ok": c.get("ok"), "n_results": c.get("n_results"), "called_at": c.get("called_at")}
        for c in raw.get("tool_calls") or []]}


def newspaper_view(raw: dict[str, Any]) -> dict[str, Any]:
    """The paper the crowd read. It holds no persona data, so it travels whole."""
    return {k: raw.get(k) for k in ("date", "generated_at", "headlines", "digest", "sections_present",
                                    "sources_ok", "sources_total", "warnings")}


def record_view(raw: dict[str, Any]) -> dict[str, Any]:
    record = {k: v for k, v in (raw.get("record") or {}).items() if k not in ("models", "total_cost_usd")}
    for key in ("cohorts", "subtype_cohorts"):
        record[key] = [{("temperament" if k == "archetype" else k): v for k, v in row.items() if k != "n_fallback"}
                       for row in record.get(key) or []]
    return {"record": record, "is_credible": raw.get("is_credible"),
            "min_credible_sample": raw.get("min_credible_sample"), "equity": raw.get("equity")}


def people_view(raw: dict[str, Any]) -> dict[str, Any]:
    """The crowd by temperament: how many, their money, their mood. No single person."""
    groups: dict[str, list[dict]] = defaultdict(list)
    for person in raw.get("people") or []:
        groups[person.get("archetype")].append(person)
    rows = []
    for temperament, people in groups.items():
        equity = sum(p.get("equity_usd") or 0 for p in people)
        rows.append({
            "temperament": temperament, "n": len(people), "equity_usd": round(equity, 2),
            "cash_usd": round(sum(p.get("cash_usd") or 0 for p in people), 2),
            "avg_pnl_pct": round(sum(p.get("pnl_pct") or 0 for p in people) / len(people), 2),
            "moods": dict(Counter(p.get("mood") for p in people)),
            "subtypes": dict(Counter(p.get("subtype") for p in people)),
            "avg_days_in_position": round(sum(p.get("days_in_position") or 0 for p in people) / len(people), 1),
        })
    return {"as_of": raw.get("as_of"), "population": raw.get("population"), "n_people": sum(r["n"] for r in rows),
            "temperaments": rows}


def beliefs_view(raw: dict[str, Any]) -> dict[str, Any]:
    """Belief notes are one person's own words, so only their counts travel."""
    by: dict[str, Counter] = defaultdict(Counter)
    for row in raw.get("beliefs") or []:
        by[temperament_of(row.get("code")) or "unknown"][str(row.get("date"))] += 1
    return {"note": "Belief notes are private to each simulated person; the desk reads only how many were written.",
            "notes_written": [{"temperament": t, "by_week": dict(c)} for t, c in by.items()]}


VIEWS = {"latest": latest_view, "day": day_view, "story": story_view, "messages": messages_view,
         "tool-calls": tool_calls_view, "newspaper": newspaper_view, "record": record_view,
         "people": people_view, "beliefs": beliefs_view}


def view_of(endpoint: str, raw: dict[str, Any]) -> dict[str, Any]:
    return VIEWS[endpoint](raw)
