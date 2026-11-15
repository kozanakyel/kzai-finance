"""What the desk's agents read of a KZAI answer: temperaments, never one person.

Each view is a whitelist over the API's JSON. A persona code becomes its temperament, texts
are scrubbed of codes, and the per-person journal, reading note, quoted evidence, life story
and belief notes do not travel. The full answer stays in ``kzai_days`` for the arithmetic.
"""
from __future__ import annotations

import hashlib
import re
from collections import Counter, defaultdict
from statistics import median
from typing import Any, Iterable

from app.kzai.temperaments import TEMPERAMENTS, scrub, temperament_of

_CROWD_KEYS = ("n_personas", "heads_buy", "heads_sell", "heads_hold", "heads_asleep", "buy_usd", "sell_usd",
               "net_flow_usd", "gross_flow_usd", "crowd_equity_usd", "flow_ratio", "activity_ratio",
               "headcount_herding", "capital_herding", "crowd_implied_move_pct", "n_reflex_orders",
               "deposits_usd", "trap_side", "pent_up_buy_usd", "pent_up_sell_usd")
_NOTE_KEYS = ("crowd_read", "what_changed", "watch_tomorrow", "game_theory_read", "market_maker_read", "crowd_memory")
_SCORED = ("population_id", "first_day", "last_day", "days_scored", "mode_counts", "calls", "directional", "neutral",
           "money")
HOW_SCORED = ("KZAI's own scorecard. A call is a day whose verdict was bullish or bearish (net flow beyond 1% of the "
              "crowd's equity); it is right when the next close moved the same way (by sign alone). Neutral days are "
              "not calls: 'flat' counts the neutral days whose next close stayed inside the band. One horizon only: "
              "the next day. The newest day waits for its next close.")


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
    return {**run_view(raw["run"]), "verdict_line": scrub(raw.get("verdict_line")), "n_days_stored": raw.get("n_days_stored")}


def day_view(raw: dict[str, Any]) -> dict[str, Any]:
    """One day in full: the run, the market and sentiment the crowd saw, and each person's
    decision as an anonymous row under their temperament (``trigger`` says whether a standing
    order or the person's own judgement placed it)."""
    view = run_view(raw["run"])
    view["market"] = raw.get("market") or view["market"]
    view["sentiment"] = raw.get("sentiment") or view["sentiment"]
    view["analyst_note"] = _scrub_deep({k: (raw.get("narrative") or {}).get(k) for k in _NOTE_KEYS})
    view["cash_share_of_equity"] = (raw.get("rule_check") or {}).get("cash_share")
    view["decisions"] = [
        {"temperament": p.get("archetype"), "action": p.get("action"), "order_usd": p.get("order_usd"),
         "trigger": p.get("trigger"), "read": p.get("read"), "conviction": p.get("conviction"), "mood": p.get("mood"),
         "asleep": p.get("asleep"), "order_source": p.get("order_source"), "pnl_pct": p.get("pnl_pct")}
        for p in raw.get("people") or []
    ]
    return view


def story_view(raw: dict[str, Any]) -> dict[str, Any]:
    """The day's patterns from the ledger: who chased the green candle, who sold the red one,
    who copied whom, which stops fired. Named by temperament. The API sends ``copied`` as
    leader -> [followers]."""
    story = raw.get("story") or {}
    tags = [{"temperament": t.get("archetype") or temperament_of(t.get("code")), "pattern": t.get("pattern"),
             "side": t.get("side"), "usd": t.get("usd"), "price": t.get("price"),
             "copied_temperament": temperament_of(t.get("leader")), "bought_price": t.get("bought_price"),
             "bought_usd": t.get("bought_usd"), "loss_pct": t.get("loss_pct"), "sold_by": t.get("by")}
            for t in story.get("tags") or []]
    pairs: Counter = Counter()
    copied = story.get("copied") or {}
    if isinstance(copied, dict):
        for leader, followers in copied.items():
            for follower in followers if isinstance(followers, list) else [followers]:
                pairs[(temperament_of(follower), temperament_of(leader))] += 1
    return {"date": story.get("date") or raw.get("date"), "previous_date": story.get("previous_date"),
            "move_pct": story.get("move_pct"), "candle_pct": story.get("candle_pct"),
            "counts": story.get("counts"), "tags": tags,
            "copied": [{"follower": f, "leader": lead, "n": n} for (f, lead), n in pairs.items()]}


def messages_view(raw: dict[str, Any]) -> dict[str, Any]:
    """Posts, direct messages and group talk. A direct message goes to a temperament; a group
    message keeps its channel's name (``fomo-chat`` is a channel, not a FOMO trader)."""
    rows = []
    for m in raw.get("messages") or []:
        to = m.get("to")
        person = temperament_of(to)
        rows.append({"round": m.get("round"), "kind": m.get("kind"), "from": temperament_of(m.get("from")),
                     "to": person or (scrub(str(to)) if to else None),
                     "to_kind": "person" if person else ("channel" if to else None),
                     "text": scrub(m.get("text")), "grounded": m.get("grounded")})
    return {"date": raw.get("date"), "messages": rows}


def tool_calls_view(raw: dict[str, Any]) -> dict[str, Any]:
    return {"date": raw.get("date"), "tool_calls": [
        {"temperament": temperament_of(c.get("code")), "tool": c.get("tool"), "arguments": _scrub_deep(c.get("arguments")),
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
    """The crowd by temperament: how many, their money, their mood, where their stops sit. No single person."""
    groups: dict[str, list[dict]] = defaultdict(list)
    for person in raw.get("people") or []:
        groups[person.get("archetype")].append(person)
    rows = []
    for temperament, people in groups.items():
        equity = sum(p.get("equity_usd") or 0 for p in people)
        cash = sum(p.get("cash_usd") or 0 for p in people)
        stops = [r["stop_loss_pct"] for r in ((p.get("reflexes") or {}) for p in people) if r.get("stop_loss_pct")]
        rows.append({
            "temperament": temperament, "n": len(people), "equity_usd": round(equity, 2),
            "cash_usd": round(cash, 2), "cash_share_pct": round(cash / equity * 100, 1) if equity else None,
            "btc_held": round(sum(p.get("units") or 0 for p in people), 4),
            "n_holding_coins": sum(1 for p in people if (p.get("units") or 0) > 0),
            "avg_pnl_pct": round(sum(p.get("pnl_pct") or 0 for p in people) / len(people), 2),
            "moods": dict(Counter(p.get("mood") for p in people)),
            "subtypes": dict(Counter(p.get("subtype") for p in people)),
            "avg_days_in_position": round(sum(p.get("days_in_position") or 0 for p in people) / len(people), 1),
            "n_with_stop_loss": len(stops), "median_stop_loss_pct": round(median(stops), 2) if stops else None,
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


def scorecard_view(raw: dict[str, Any]) -> dict[str, Any]:
    """The live crowd's calls in full (every bullish or bearish day and what the next close did),
    the older crowds as one summary line each."""
    crowds = raw.get("crowds") or []
    live = next((c for c in crowds if c.get("population_id") == raw.get("live_population")), crowds[-1] if crowds else {})
    days = live.get("days") or []
    band = (live.get("neutral") or {}).get("band_pct") or 1.0
    calls = [d for d in days if d.get("verdict") in ("bullish", "bearish")]
    directional = live.get("directional") or {}
    return {
        "how_scored": HOW_SCORED, "symbol": raw.get("symbol"),
        "live_crowd": {**{k: live.get(k) for k in _SCORED},
                       "hit_rate_pct": round(directional["hits"] / directional["n"] * 100, 1) if directional.get("n") else None,
                       "calls": calls, "wrong_days": [d["date"] for d in calls if d.get("hit") is False],
                       "neutral_days_that_moved_more_than_band": [
                           {"date": d["date"], "next_move_pct": d.get("next_move_pct")} for d in days
                           if d.get("verdict") == "neutral" and d.get("next_move_pct") is not None
                           and abs(d["next_move_pct"]) > band]},
        "older_crowds": [{k: c.get(k) for k in _SCORED} for c in crowds if c is not live],
    }


def anchors_view(raw: dict[str, Any]) -> dict[str, Any]:
    """The hash chain over the stored days: which day is fingerprinted, under which root, and
    whether its Bitcoin timestamp is confirmed yet."""
    rows = []
    for a in raw.get("anchors") or []:
        manifest = a.get("manifest") or {}
        rows.append({k: a.get(k) for k in ("day", "root", "prev_root", "public_hash", "full_hash", "ots_status",
                                           "bitcoin_height", "created_at", "note")}
                    | {"manifest": {"spec": manifest.get("spec"), "n_tables": len(manifest.get("tables") or {}),
                                    "n_run_keys": len(manifest.get("run_keys") or [])}})
    return {"population": raw.get("population"), "symbol": raw.get("symbol"), "n_anchors": len(rows), "anchors": rows}


# ── voices: a day's journal lines, anonymous and without wallet figures ─────

_NUM = r"\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?"
_PRICE_BEFORE = re.compile(
    r"\b(?:at|close|closed|closing|closes|price|prices|priced|to|from|above|below|under|over|near|around|toward|towards|"
    r"through|past|reclaim|reclaimed|cleared|clear|break|broke|until|than|between|and|or|of)\s+"
    r"(?:(?:the|my|a|an|its|that|this|today's|yesterday's|room's|feed's)\s+)?\$?$", re.IGNORECASE)
_PRICE_AFTER = re.compile(
    r"^k?\s+(?:\w+\s+)?(?:support|supports|line|lines|level|levels|resistance|cluster|floor|ceiling|swing|area|zone|mark|"
    r"handle|break|entry|average|cost|low|lows|high|highs|target|stop|print|close|tick|wall|band|range|pivot)\b", re.IGNORECASE)
_COINS = re.compile(rf"(?:\b(all|the|my)\s+)?(?:{_NUM})\s*(?:BTC|bitcoins?|coins?)\b", re.IGNORECASE)
_IN_CASH = re.compile(rf"\$?\b(?:{_NUM})(?=\s+(?:(?:stayed|stays|sits|sat|is|was|remains|remained|left|kept|held)\s+)?"
                      r"(?:in|as)\s+(?:cash|the account|the bank|dollars))", re.IGNORECASE)
_CASH_AT = re.compile(rf"(\b(?:cash|money|savings|balance|account|wallet)\b(?:\s+\w+){{0,3}}?\s+"
                      rf"(?:at|of|is|was|to|stays|stayed|sits|sat|remains)\s+)\$?(?:{_NUM})", re.IGNORECASE)
_MONEY_VERB = re.compile(rf"(\b(?:spent|spend|spending|put|putting|added|adding|invested|paid|deposited|withdrew|lost|gained|"
                         rf"made|realized|realised|loss of|gain of|profit of|worth|buy of|sell of|order of|sale of|"
                         rf"purchase of|ticket of|buy:|sell:)\s+)\$?({_NUM})(?!\s*%|[\d.,]\d|\s*(?:BTC|bitcoins?|coins?)\b)",
                         re.IGNORECASE)
_MONEY = re.compile(rf"\$\s?({_NUM})(k\b)?|\b({_NUM})\s*(?:dollars|usd)\b|\b(\d{{1,3}}(?:,\d{{3}})+\.\d{{2}}|\d{{3,}}\.\d{{2}})\b(?!\s*%)",
                    re.IGNORECASE)
_REASON = re.compile(r"\b(?:so|because|since|but|until|unless|rather than|instead|while|though|although|means|meant)\b",
                     re.IGNORECASE)
_ORDER_BY = {"stop_loss": "a stop-loss order", "take_profit": "a take-profit order", "dca": "a scheduled buy",
             "rebalance_buy": "a rebalancing band", "rebalance_sell": "a rebalancing band"}
VOICES_NOTE = ("The simulated people's own words, by temperament only. Quote a line exactly as given, with its "
               "temperament and day. [Brackets] mark a person's own dollar sums and coin holdings, which Kirke removed.")


def _number(text: str) -> float:
    return float(text.replace(",", ""))


def redact_wallet(text: str | None, closes: Iterable[float] = ()) -> str | None:
    """Take one person's own money out of a text: coin holdings become "[my coins]", cash balances and order
    sums become "[amount]". Prices stay: a stored close, or a number standing next to a price word ("at",
    "under the ... support", "my ... entry")."""
    if not text:
        return text
    known = {round(c, 2) for c in closes if c}
    out = _COINS.sub(lambda m: {"all": "[all my coins]", "the": "[my coins]", "my": "[my coins]"}.get(
        (m.group(1) or "").lower(), "[coins]"), text)
    out = _IN_CASH.sub("[amount]", out)
    out = _CASH_AT.sub(lambda m: m.group(1) + "[amount]", out)
    out = _MONEY_VERB.sub(lambda m: m.group(1) + "[amount]" if _number(m.group(2)) >= 100 else m.group(0), out)

    def money(m: re.Match) -> str:
        number = m.group(1) or m.group(3) or m.group(4)
        if _number(number) < 100 and not m.group(2):
            return m.group(0)
        if round(_number(number), 2) in known:
            return m.group(0)
        if _PRICE_BEFORE.search(out[max(0, m.start() - 40):m.start()]) or _PRICE_AFTER.search(out[m.end():m.end() + 40]):
            return m.group(0)
        return "[amount]"

    return _MONEY.sub(money, out)


def voices_view(raw: dict[str, Any], closes: Iterable[float] = (), limit: int = 12) -> dict[str, Any]:
    """Up to ``limit`` journal lines of one stored day, anonymous: everyone who traded by their own decision,
    then, temperament by temperament, those who waited with a reason, and at most two whose standing order
    traded for them. Codes are scrubbed and a person's own dollar sums and coin holdings removed."""
    closes = list(closes) or [raw["run"].get("close") or 0]
    rows = []
    for p in raw.get("people") or []:
        journal = (p.get("journal") or "").strip()
        if not journal or p.get("asleep"):
            continue
        did = {"BUY": "bought", "SELL": "sold"}.get(str(p.get("action") or "").upper(), "held")
        trigger = str(p.get("trigger") or "").lower()
        standing = trigger not in ("", "judgement", "none")
        read = p.get("read")
        score = ((3 if did != "held" and not standing else 0)
                 + (2 if (read, did) in (("bearish", "bought"), ("bullish", "sold")) else 0)
                 + (1 if _REASON.search(journal) else 0) + (1 if did == "held" and read in ("bearish", "bullish") else 0))
        rows.append({"temperament": p.get("archetype"), "did": did,
                     "order_by": _ORDER_BY.get(trigger, trigger.replace("_", " ")) if standing else "their own decision",
                     "read": read, "mood": p.get("mood"), "journal": redact_wallet(scrub(journal), closes),
                     "read_note": redact_wallet(scrub(p.get("read_note") or ""), closes) or None,
                     "_score": score, "_standing": standing})
    ranked = sorted(rows, key=lambda r: -r["_score"])
    picked = [r for r in ranked if r["did"] != "held" and not r["_standing"]][:limit]
    fired = [r for r in ranked if r["_standing"]][:2]
    room = max(0, limit - len(picked) - len(fired))
    waiting: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for r in ranked:
        if r["did"] == "held" and not r["_standing"]:
            waiting[r["temperament"]].append(r)
    order = [t for t in TEMPERAMENTS if t in waiting] + [t for t in waiting if t not in TEMPERAMENTS]
    held: list[dict[str, Any]] = []
    while len(held) < room and any(waiting.values()):
        for t in order:
            if waiting[t] and len(held) < room:
                held.append(waiting[t].pop(0))
    chosen = (picked + held + fired)[:limit]
    run = raw["run"]
    return {"date": run.get("simulation_date"), "mode": run.get("mode"), "close": run.get("close"),
            "n_people": len(raw.get("people") or []), "n_journals": len(rows), "shown": len(chosen), "note": VOICES_NOTE,
            "voices": [{k: v for k, v in r.items() if not k.startswith("_")} for r in chosen]}


def proof_view(day: str, url: str, content: bytes) -> dict[str, Any]:
    """What the proof file is, without the bytes: its size, its hash and whether it is an
    OpenTimestamps proof."""
    return {"day": day, "url": url, "bytes": len(content), "sha256": hashlib.sha256(content).hexdigest(),
            "format": "OpenTimestamps proof" if content.startswith(b"\x00OpenTimestamps\x00\x00Proof\x00") else "unknown"}


VIEWS = {"latest": latest_view, "day": day_view, "story": story_view, "messages": messages_view,
         "tool-calls": tool_calls_view, "newspaper": newspaper_view, "record": record_view,
         "people": people_view, "beliefs": beliefs_view, "scorecard": scorecard_view, "anchors": anchors_view}


def view_of(endpoint: str, raw: dict[str, Any]) -> dict[str, Any]:
    return VIEWS[endpoint](raw)
