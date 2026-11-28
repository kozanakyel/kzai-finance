"""KZAI through its real read-only API: every route answers, the views name temperaments only,
and the local day cache gives the crowd arithmetic (said and did, flows, where the selling came
from, the week in totals, the scorecard, similar days)."""
from __future__ import annotations

import json
import re
from datetime import date

import pytest

from app.crowd import compute
from app.kzai.client import kzai_get, kzai_health, kzai_proof, kzai_url
from app.kzai.days import calendar, days_of, load_days, sync_days
from app.kzai.temperaments import TEMPERAMENTS, has_persona_code, scrub, temperament_of
from app.kzai.views import proof_view, redact_wallet, view_of, voices_view

DAY = date(2026, 11, 13)
WEEK = (date(2026, 11, 8), date(2026, 11, 14))


async def test_health_and_every_route_answers():
    assert (await kzai_health())["status"] == "ok"
    for endpoint, day in (("latest", None), ("record", None), ("people", None), ("beliefs", None), ("scorecard", None),
                          ("anchors", None), ("day", DAY), ("story", DAY), ("messages", DAY), ("tool-calls", DAY),
                          ("newspaper", DAY)):
        url, raw = await kzai_get(endpoint, day)
        view = view_of(endpoint, raw)
        text = json.dumps(view, ensure_ascii=False)
        assert url == kzai_url(endpoint, day)
        assert not has_persona_code(text), f"{endpoint} view leaks a persona code"
        for private in ("journal", "backstory", "read_note"):
            assert f'"{private}"' not in text, f"{endpoint} view carries {private}"
        print(f"{endpoint:<11} {len(json.dumps(raw)):>7} -> {len(text):>6} chars")


async def test_scorecard_anchors_and_proof():
    _, raw = await kzai_get("scorecard")
    view = view_of("scorecard", raw)
    live = view["live_crowd"]
    assert live["population_id"] == raw["live_population"] and view["older_crowds"]
    assert live["directional"]["n"] == len(live["calls"]) >= 16
    assert all(c["verdict"] in ("bullish", "bearish") for c in live["calls"])
    assert {"2026-10-05", "2026-10-08", "2026-11-10"} <= set(live["wrong_days"])

    _, raw = await kzai_get("anchors")
    anchors = view_of("anchors", raw)
    assert anchors["n_anchors"] >= 2 and all(len(a["root"]) == 64 for a in anchors["anchors"])
    assert set(anchors["anchors"][0]["manifest"]) == {"spec", "n_tables", "n_run_keys"}
    day = anchors["anchors"][-1]["day"]
    url, content = await kzai_proof(day)
    proof = proof_view(day, url, content)
    assert proof["format"] == "OpenTimestamps proof" and proof["bytes"] > 100 and len(proof["sha256"]) == 64


async def test_day_view_keeps_what_the_crowd_said_and_did():
    _, raw = await kzai_get("day", DAY)
    view = view_of("day", raw)
    assert view["said"]["heads_bearish"] == 36 and view["did"]["heads_sell"] == 2 and view["did"]["heads_buy"] == 3
    assert len(view["decisions"]) == 38 and {d["temperament"] for d in view["decisions"]} == set(TEMPERAMENTS)
    assert "code" not in view["decisions"][0] and 0 < view["cash_share_of_equity"] < 1
    assert not {"analyst_note", "forced_flows_at_shocks"} & set(view) and "trap_side" not in view["did"], \
        "what KZAI no longer sends is not read, even from an old day that still has it"
    assert {d["trigger"] for d in view["decisions"]} <= {"judgement", "none", "stop_loss", "dca", "rebalance_buy",
                                                         "rebalance_sell", "take_profit"}


async def test_story_reads_leader_to_followers():
    """On 1 November one FOMO trader was copied by six others: the API sends leader -> [followers]."""
    _, raw = await kzai_get("story", date(2026, 11, 1))
    copied = view_of("story", raw)["copied"]
    assert copied == [{"follower": "fomo_trader", "leader": "fomo_trader", "n": 6}]


async def test_a_group_channel_is_not_a_temperament():
    _, raw = await kzai_get("messages", DAY)
    rows = view_of("messages", raw)["messages"]
    groups = [m for m in rows if m["kind"] == "group"]
    assert groups and {m["to"] for m in groups} <= {"fomo-chat", "cautious-circle", "macro-desk", "chart-room"}
    assert all(m["to_kind"] == "channel" for m in groups)
    assert all(m["to"] in TEMPERAMENTS and m["to_kind"] == "person" for m in rows if m["kind"] == "dm")


def test_persona_codes_become_temperaments():
    assert temperament_of("CAUT-10") == "cautious_investor" and temperament_of("btc") is None
    assert temperament_of("fomo-chat") is None and temperament_of("fomo-03") == "fomo_trader"
    assert scrub("WHALE-02 bought and FOMO-03 copied") == "a whale bought and a FOMO trader copied"
    # lists of codes, as KZAI's own notes write them, become a count said once
    assert scrub("six FOMO traders, FOMO-02, 05, 06, 07, 08 and 09, bought alongside him") == \
        "six FOMO traders, bought alongside him"
    assert scrub("Seven FOMO traders, FOMO-01, 02, 05, 06, 07, 08 and 09, copied FOMO-03's light buy") == \
        "Seven FOMO traders, copied a FOMO trader's light buy"
    assert scrub("fomo-02, fomo-08, fomo-05, same here") == "three FOMO traders, same here"
    assert scrub("panic-02 fair enough") == "a panic seller fair enough"
    # numbers that are prices or quantities stay
    assert scrub("SPEC-01, 81,500 in your journal") == "a speculator, 81,500 in your journal"
    assert scrub("FOMO-05, 8.1 is a rotten number") == "a FOMO trader, 8.1 is a rotten number"
    assert scrub("FOMO-05, 10 days later") == "a FOMO trader, 10 days later"
    assert has_persona_code("fomo-05 said") and not has_persona_code("posted in fomo-chat")
    # the crowd names each other by the bare number too
    assert scrub("Held today, same as 03 and 05.") == "Held today, same as two other members."
    assert scrub("even with 03's no adds on my screen") == "even with another member's no adds on my screen"
    assert scrub("at 03:00 UTC on Nov 03, down 0.5 and 05%") == "at 03:00 UTC on Nov 03, down 0.5 and 05%"


def test_wallet_figures_leave_a_journal_line_and_prices_stay():
    closes = [74404.87, 75038.27, 86512.98]
    cases = {
        "I kept all 0.850615 BTC and the bounce to 75038.27 changed nothing": "I kept [all my coins] and the bounce to 75038.27 changed nothing",
        "Held the 0.402976 BTC through a red morning at 86252.76": "Held [my coins] through a red morning at 86252.76",
        "No setup, nothing placed, cash stays at 56225.14.": "No setup, nothing placed, cash stays at [amount].",
        "The money stays untouched at 56225.14, the night pull is loud": "The money stays untouched at [amount], the night pull is loud",
        "the 112511.68 stayed in cash": "the [amount] stayed in cash",
        "Scheduled buy: $5,298 as every week": "Scheduled buy: [amount] as every week",
        "I put 16427.40 into the band": "I put [amount] into the band",
        "sits below the $83,000 support I was watching": "sits below the $83,000 support I was watching",
        "still under my $86,512.98 entry and under 83,551": "still under my $86,512.98 entry and under 83,551",
        "Close 74404.87, up 0.94 on the day, the stop at -6.9 alone": "Close 74404.87, up 0.94 on the day, the stop at -6.9 alone",
    }
    for before, after in cases.items():
        assert redact_wallet(before, closes) == after


async def test_voices_are_anonymous_and_carry_no_wallet_figure():
    days = await load_days()
    closes = [d["run"]["close"] for d in days]
    for day in [d for d in days if d["run"]["simulation_date"] in ("2026-11-08", "2026-11-10", "2026-11-14")]:
        view = voices_view(day, closes)
        lines = view["voices"]
        assert 0 < len(lines) <= 12 and view["shown"] == len(lines)
        text = json.dumps(view, ensure_ascii=False)
        assert not has_persona_code(text)
        assert not re.search(r"\d+\.\d{3,}\s*BTC", text), "a coin holding reached the voices"
        assert all(line["temperament"] in TEMPERAMENTS and line["journal"] for line in lines)
        own = [line for line in lines if line["order_by"] == "their own decision" and line["did"] != "held"]
        people = [p for p in day["people"] if p.get("trigger") == "judgement" and p.get("action") in ("BUY", "SELL")]
        assert len(own) == min(len(people), 12), "everyone who traded by choice speaks first"
        assert sum(1 for line in lines if line["order_by"] != "their own decision") <= 2
        print(day["run"]["simulation_date"], len(lines), lines[0]["temperament"], lines[0]["journal"][:90])


async def test_a_day_needs_its_date():
    with pytest.raises(ValueError):
        kzai_url("story")
    with pytest.raises(ValueError):
        kzai_url("anchor-proof")


async def test_day_cache_and_crowd_arithmetic(run_state):
    synced = await sync_days()
    days = await load_days()
    assert len(days) == synced["n_days"] >= 42 and synced["n_missing"] == 0
    assert await days_of(run_state) == days and run_state.days is not None
    rows = calendar(days)
    assert rows[0]["date"] == "2026-10-04" and {r["mode"] for r in rows} == {"replay", "live"}
    assert all(0 < r["cash_share"] < 1 for r in rows if r["cash_share"] is not None)

    start = date(2026, 11, 9)
    said = compute.said_vs_did(days, start, DAY)
    assert [(r["read_bearish"], r["sellers"]) for r in said] == [(30, 5), (31, 8), (27, 1), (25, 11), (36, 2)]
    flow = compute.net_flow_by_day(days, start, DAY)
    assert [round(r["net_flow_usd"] / 1000) for r in flow["days"]] == [-158, -292, 68, -197, 5]
    assert flow["n_days_net_out"] == 3
    by = {r["temperament"]: r for r in compute.flow_by_temperament(days, start, DAY)["temperaments"]}
    assert set(by) == set(TEMPERAMENTS) and sum(r["n_people"] for r in by.values()) == 38
    assert round(sum(r["net_usd"] for r in by.values())) == round(flow["total_net_flow_usd"])

    temperaments = compute.said_vs_did_by_temperament(days, start, DAY)
    assert temperaments["crowd"]["person_days"] == 5 * 38
    assert temperaments["crowd"]["read_bearish"] == sum(r["read_bearish"] for r in said)

    similar = compute.similar_days(days, focus=DAY, max_change_7d_pct=-8, max_rsi=30)
    assert similar["n_days_in_record"] == len(days) and similar["n"] == len(similar["days"])
    assert all(d["date"] != str(DAY) and d["change_7d_pct"] <= -8 and d["rsi"] <= 30 for d in similar["days"])
    nearest = compute.similar_days(days, focus=WEEK[1])
    assert nearest["n"] == 6 and all(d["date"] != str(WEEK[1]) for d in nearest["days"])
    assert "next_day_pct" in nearest["days"][0]
    print("similar days:", similar["n"], [d["date"] for d in similar["days"]], "nearest:", [d["date"] for d in nearest["days"]])


async def test_stop_losses_did_the_selling_in_issue_one_week():
    """Issue 1 (8-14 November): the selling came from stop-loss orders, not from choices."""
    days = await load_days()
    sells = compute.sell_source(days, *WEEK)
    runs = [d["run"] for d in days if str(WEEK[0]) <= d["run"]["simulation_date"] <= str(WEEK[1])]
    assert round(sells["sell_usd"]) == round(sum(r["sell_usd"] for r in runs)), "every dollar sold has a source"
    assert sells["stop_loss_share_pct"] == 94.4 and sells["sell_orders_by_source"]["stop_loss"] == 20
    assert sells["by_temperament"][0]["temperament"] == "fomo_trader"
    assert [d["date"] for d in sells["days"]] == [r["simulation_date"] for r in runs]

    week = compute.week_totals(days, *WEEK)
    assert week["n_days"] == 7 and week["modes"] == {"live": 7}
    assert round(week["net_flow_usd"]) == round(week["buy_usd"] - week["sell_usd"]) == -533325
    assert week["btc_change_pct"] == -13.41 and week["crowd_equity_change_pct"] == -5.83
    assert week["verdict_counts"] == {"neutral": 4, "bearish": 3} and week["stop_loss_share_of_selling_pct"] == 94.4
    assert week["cash_share_of_equity"]["2026-11-14"] == pytest.approx(0.5999)

    _, raw = await kzai_get("scorecard")
    calls = compute.scorecard_calls(view_of("scorecard", raw), days)
    assert calls["n_calls"] >= 16 and calls["n_right"] + calls["n_wrong"] <= calls["n_calls"]
    assert {"2026-10-05", "2026-11-10"} <= set(calls["wrong_days"])
    assert all(c["outcome"] in ("right", "wrong", "waiting") for c in calls["calls"])
