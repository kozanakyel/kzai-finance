"""KZAI through its real read-only API: every route answers, the views name temperaments only,
and the local day cache gives the arithmetic the plan's mock-up was drawn from."""
from __future__ import annotations

import json
from datetime import date

import pytest

from desk.crowd import compute
from desk.kzai.client import kzai_get, kzai_health, kzai_url
from desk.kzai.days import calendar, load_days, sync_days
from desk.kzai.temperaments import TEMPERAMENTS, has_persona_code, scrub, temperament_of
from desk.kzai.views import view_of

DAY = date(2026, 11, 13)


async def test_health_and_every_route_answers():
    assert (await kzai_health())["status"] == "ok"
    for endpoint, day in (("latest", None), ("record", None), ("people", None), ("beliefs", None), ("day", DAY),
                          ("story", DAY), ("messages", DAY), ("tool-calls", DAY), ("newspaper", DAY)):
        url, raw = await kzai_get(endpoint, day)
        view = view_of(endpoint, raw)
        text = json.dumps(view, ensure_ascii=False)
        assert url == kzai_url(endpoint, day)
        assert not has_persona_code(text), f"{endpoint} view leaks a persona code"
        for private in ("journal", "backstory", "read_note"):
            assert f'"{private}"' not in text, f"{endpoint} view carries {private}"
        print(f"{endpoint:<11} {len(json.dumps(raw)):>7} -> {len(text):>6} chars")


async def test_day_view_keeps_what_the_crowd_said_and_did():
    _, raw = await kzai_get("day", DAY)
    view = view_of("day", raw)
    assert view["said"]["heads_bearish"] == 36 and view["did"]["heads_sell"] == 2 and view["did"]["heads_buy"] == 3
    assert len(view["decisions"]) == 38 and {d["temperament"] for d in view["decisions"]} == set(TEMPERAMENTS)
    assert "code" not in view["decisions"][0]


def test_persona_codes_become_temperaments():
    assert temperament_of("CAUT-10") == "cautious_investor" and temperament_of("btc") is None
    assert scrub("WHALE-02 bought and FOMO-03 copied") == "a whale bought and a FOMO trader copied"


async def test_a_day_needs_its_date():
    with pytest.raises(ValueError):
        kzai_url("story")


async def test_day_cache_and_crowd_arithmetic():
    synced = await sync_days()
    days = await load_days()
    assert len(days) == synced["n_days"] >= 42 and synced["n_missing"] == 0
    rows = calendar(days)
    assert rows[0]["date"] == "2026-10-04" and {r["mode"] for r in rows} == {"replay", "live"}

    start = date(2026, 11, 9)
    said = compute.said_vs_did(days, start, DAY)
    assert [(r["read_bearish"], r["sellers"]) for r in said] == [(30, 5), (31, 8), (27, 1), (25, 11), (36, 2)]
    flow = compute.net_flow_by_day(days, start, DAY)
    assert [round(r["net_flow_usd"] / 1000) for r in flow["days"]] == [-158, -292, 68, -197, 5]
    assert flow["n_days_net_out"] == 3
    by = {r["temperament"]: r for r in compute.flow_by_temperament(days, start, DAY)["temperaments"]}
    assert set(by) == set(TEMPERAMENTS) and sum(r["n_people"] for r in by.values()) == 38
    assert round(sum(r["net_usd"] for r in by.values())) == round(flow["total_net_flow_usd"])

    similar = compute.similar_days(days, focus=DAY, max_change_7d_pct=-8, max_rsi=30)
    assert similar["n_days_in_record"] == len(days) and similar["n"] == len(similar["days"])
    assert all(d["date"] != str(DAY) and d["change_7d_pct"] <= -8 and d["rsi"] <= 30 for d in similar["days"])
    print("similar days:", similar["n"], [d["date"] for d in similar["days"]])
