"""The crowd desk's tools against the real KZAI API and the stored days: every answer is filed as
evidence, names temperaments only, and a tool never raises."""
from __future__ import annotations

import asyncio
import json

from app.kzai.temperaments import has_persona_code
from app.tools import crowd
from app.tools.crowd import toolset

WEEK = {"start": "2026-11-08", "end": "2026-11-14"}
DAY = "2026-11-13"


def _ok(answer: dict, private: tuple[str, ...] = ("journal", "backstory", "read_note")) -> dict:
    assert answer["ok"], answer
    assert answer["evidence"].startswith("E")
    assert not has_persona_code(json.dumps(answer, ensure_ascii=False)), "a persona code reached the desk"
    for key in private:
        assert f'"{key}"' not in json.dumps(answer)
    return answer["data"]


def test_every_tool_tells_the_model_what_it_returns():
    assert len(toolset.tools) == 22
    for name, tool in toolset.tools.items():
        assert len(tool.description) > 80, name
        for arg, schema in tool.function_schema.json_schema["properties"].items():
            assert schema.get("description"), f"{name}({arg}) has no description"


async def test_reading_the_record_and_a_day(ctx):
    latest, record, day, story, paper, section, messages, people, beliefs, scorecard, anchors, cal = await asyncio.gather(
        crowd.crowd_latest(ctx), crowd.crowd_record(ctx), crowd.crowd_day(ctx, DAY), crowd.crowd_story(ctx, "2026-11-01"),
        crowd.crowd_newspaper(ctx, DAY), crowd.crowd_newspaper(ctx, DAY, "technical_trading"),
        crowd.crowd_messages(ctx, DAY, kind="group", limit=5), crowd.crowd_people(ctx), crowd.crowd_beliefs(ctx),
        crowd.crowd_scorecard(ctx), crowd.crowd_anchors(ctx, "2026-11-14"), crowd.crowd_calendar(ctx, **WEEK))
    assert _ok(latest)["verdict"] in ("bullish", "bearish", "neutral")
    assert _ok(record)["record"]["n_runs"] >= 42
    assert len(_ok(day)["decisions"]) == 38
    assert _ok(story)["copied"] == [{"follower": "fomo_trader", "leader": "fomo_trader", "n": 6}]
    digest = _ok(paper)["digest"]
    assert len(digest) >= 5 and all(len(v) <= crowd.NEWS_CHARS + 6 for v in digest.values() if isinstance(v, str))
    assert list(_ok(section)["digest"]) == ["technical_trading"]
    talk = _ok(messages)
    assert talk["shown"] == 5 and all(m["kind"] == "group" and m["to_kind"] == "channel" for m in talk["messages"])
    assert all(m["from_did"] in ("bought", "sold", "held") for m in talk["messages"])
    assert sum(r["n"] for r in _ok(people)["temperaments"]) == 38
    assert _ok(beliefs)["notes_written"]
    card = _ok(scorecard)
    assert card["n_calls"] >= 16 and card["hit_rate_pct"] and card["calls"][0]["outcome"] in ("right", "wrong")
    chain = _ok(anchors)
    assert chain["proof"]["format"] == "OpenTimestamps proof"
    assert [r["date"] for r in _ok(cal)["days"]] == [f"2026-11-{d:02d}" for d in range(8, 15)]


async def test_the_arithmetic(ctx):
    said, by_temp, flow, temps, sells, week, traces, one_day, mood = await asyncio.gather(
        crowd.said_vs_did(ctx, **WEEK), crowd.said_vs_did(ctx, **WEEK, by_temperament=True), crowd.net_flow(ctx, **WEEK),
        crowd.flow_by_temperament(ctx, **WEEK), crowd.sell_source(ctx, **WEEK), crowd.week_totals(ctx, **WEEK),
        crowd.crowd_traces(ctx, **WEEK), crowd.crowd_traces(ctx, start="2026-11-12", end="2026-11-12"),
        crowd.crowd_mood(ctx, **WEEK))
    assert len(_ok(said)["days"]) == 7
    assert _ok(by_temp)["crowd"]["person_days"] == 7 * 38
    assert _ok(flow)["n_days"] == 7
    assert len(_ok(temps)["temperaments"]) == 6
    assert _ok(sells)["stop_loss_share_pct"] == 94.4
    totals = _ok(week)
    assert totals["stop_loss_share_of_selling_pct"] == 94.4 and totals["btc_change_pct"] == -13.41
    assert _ok(traces)["counts"]["stopped_out"] == 20
    assert _ok(one_day)["counts"]["stopped_out"] == 10
    assert len(_ok(mood)["days"]) == 7
    themes = _ok(await crowd.crowd_themes(ctx, "etf, outflow", **WEEK))
    assert themes["n_days"] == 7 and themes["person_days_naming_it"] > 0
    assert themes["of_them_bought"] + themes["of_them_sold"] + themes["of_them_held"] == themes["person_days_naming_it"]
    assert ctx.deps.days, "the run keeps its KZAI days"
    rows = [r for r in ctx.deps.log.rows.values() if r.kind.startswith("crowd.")]
    assert len(rows) >= 9, "every computed answer is evidence"


async def test_voices(ctx):
    voices = _ok(await crowd.crowd_voices(ctx, "2026-11-10"), private=("backstory",))
    assert 0 < voices["shown"] <= 12 and voices["note"].startswith("The simulated people's own words")
    assert {"temperament", "did", "order_by", "read", "mood", "journal", "read_note"} == set(voices["voices"][0])
    assert "code" not in json.dumps(voices["voices"])
    missing = await crowd.crowd_voices(ctx, "2020-01-01")
    assert missing["ok"] is False and "no stored KZAI day" in missing["error"]


async def test_similar_days(ctx):
    nearest = _ok(await crowd.similar_days(ctx, focus="2026-11-14"))
    assert nearest["n"] == 6 and nearest["method"].startswith("the 6 nearest")
    fear = _ok(await crowd.similar_days(ctx, focus="2026-11-14", min_read_bearish=30, verdict="neutral"))
    assert fear["n"] >= 5 and all(d["read_bearish"] >= 30 and d["verdict"] == "neutral" for d in fear["days"])
    later = _ok(await crowd.similar_days(ctx))
    assert later["focus_day"] <= str(ctx.deps.window_end)


async def test_a_tool_never_raises(ctx):
    for answer in await asyncio.gather(crowd.crowd_day(ctx, "14 Nov"), crowd.net_flow(ctx, start="2026-11-14", end="2026-11-08"),
                                       crowd.crowd_newspaper(ctx, DAY, "no_such_section"), crowd.crowd_day(ctx, "2020-01-01")):
        assert answer["ok"] is False and answer["error"], answer
