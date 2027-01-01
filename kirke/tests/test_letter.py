"""The weekly letter without a model: the SQL record, the scan, the pictures, the checks and the page."""
from __future__ import annotations

import asyncio
from datetime import date, timedelta

import pytest
from pydantic_ai import ToolReturn

from app.agents.guards.letter import letter_problems
from app.agents.letter.types import LetterOutput, assemble
from app.charts import picture
from app.crowd.record import Record, sides
from app.crowd.signals import scan
from app.documents.render import render_page
from app.evidence.figures import unheld
from app.sources.news import themes
from app.kzai.days import days_of
from app.kzai.temperaments import has_persona_code
from app.tools.letter import draw_flow, draw_picture, query_record

END = date(2026, 12, 26)
BARS = {"height": {"step": 30}, "mark": "bar",
        "encoding": {"y": {"field": "who", "type": "nominal"}, "x": {"field": "n", "type": "quantitative"}, "color": {"value": "$crowd"}}}


@pytest.fixture
async def letter_state(run_state):
    days = [d for d in await days_of(run_state) if d["run"]["simulation_date"] <= str(END)]
    run_state.kind, run_state.tier, run_state.days = "weekly", "weekly_issue", days
    run_state.window_start, run_state.window_end = END - timedelta(days=6), END
    run_state.record = Record({"bitcoin": days}, {"2026-12-26": {"close": 49345.75}, "2026-12-27": {"close": 1.0}}, end=END)
    return run_state


async def test_the_record_stops_at_the_week_and_only_reads(letter_state):
    record = letter_state.record
    assert record.query("SELECT MAX(date) d FROM people")[1] == [{"d": "2026-12-26"}]
    assert record.query("SELECT COUNT(*) n FROM market")[1] == [{"n": 1}]
    assert record.query("SELECT MIN(order_usd) v FROM people")[1][0]["v"] >= 0
    for sql in ("DELETE FROM days", "PRAGMA table_info(days)", "SELECT load_extension('x')", "SELECT 1 a; SELECT 2 b", "SELECT date, date FROM days"):
        with pytest.raises((ValueError, Exception)):
            record.query(sql)
    with pytest.raises(ValueError, match="too long"):
        record.query("WITH RECURSIVE a(x) AS (SELECT 1 UNION ALL SELECT x+1 FROM a) SELECT COUNT(*) n FROM a")
    assert sides("select * from people join market using(date)") == {"crowd", "market"}
    assert sides("SELECT * FROM market WHERE date > DATE('x', '-7 days')") == {"market"}


async def test_queries_asked_at_once_all_answer(letter_state, ctx):
    asked = [query_record(ctx, "n", f"SELECT temperament, COUNT(*) AS n{i} FROM people GROUP BY 1") for i in range(12)]
    assert all(r["ok"] for r in await asyncio.wait_for(asyncio.gather(*asked), 20))


async def test_the_scan_matches_the_stored_week(letter_state):
    found = scan(letter_state.record, "2026-12-20")
    by_name = {r["signal"]: r for r in found["signals"]}
    assert found["n_earlier_weeks"] == 11
    assert by_name["bought_naming_another"]["this_week"] == 67.8
    assert by_name["bearish_then_sold"]["this_week"] == 0.0
    assert all(0 <= r["this_week"] <= 100 for r in found["signals"] if r["unit"].startswith("%") and r["signal"] != "largest_daily_move")


def test_figures_are_held_to_their_rows():
    rows = [{"rows": [{"usd": 134602.18, "share": 0.677, "n": 18}]}]
    assert unheld("18 purchases worth $134,602, or $135k and 68%, on 21 December 2026 [E4].", rows) == []
    assert unheld("19 purchases worth $136k, or 66.9%", rows) == ["19", "$136k", "66.9%"]
    assert unheld("ETFs took in $1.6bn", [{"value": 1600.0}]) == []


def test_a_spec_may_not_carry_numbers_or_colours():
    tables = {"E1": [{"who": "Whales", "n": 3}]}
    assert picture.spec_problems(BARS, tables) == []
    assert picture.spec_problems({**BARS, "data": {"values": [{"n": 9}]}}, tables)
    assert picture.spec_problems({**BARS, "data": {"url": "https://x.y/z"}}, tables)
    assert picture.spec_problems({"mark": {"type": "bar", "color": "#ff0000"}, "encoding": {"x": {"field": "nope"}}}, tables)


async def test_a_picture_has_three_drawings_and_no_codes(letter_state, ctx):
    asked = await query_record(ctx, "who bought", "SELECT temperament AS who, SUM(action='BUY') AS n FROM people GROUP BY 1")
    market = await query_record(ctx, "closes", "SELECT date, close FROM market")
    drawn = await draw_picture(ctx, "FOMO traders bought most", "Purchases.", [asked["evidence"], market["evidence"]], BARS)
    assert isinstance(drawn, ToolReturn) and drawn.return_value["ok"]
    assert letter_state.charts[drawn.return_value["picture"]].also == [market["evidence"]]
    svg = letter_state.chart_svgs[drawn.return_value["picture"]]
    assert [svg.count(f'class="{c}"') for c in ("narrow", "wide", "paper")] == [1, 1, 1]
    coded = await query_record(ctx, "who", "SELECT person AS who, COUNT(*) AS n FROM people GROUP BY 1 LIMIT 3")
    assert (await draw_picture(ctx, "t", "r", [coded["evidence"]], BARS))["ok"] is False
    flow = await query_record(ctx, "flow", "SELECT 'Leader' AS source, 'Trader '||DENSE_RANK() OVER (ORDER BY person) AS target, "
                              "SUM(order_usd) AS value FROM names WHERE action='BUY' AND week_start='2026-12-20' AND source='chosen' GROUP BY person")
    assert (await draw_flow(ctx, "t", "r", flow["evidence"], "a", "b")).return_value["ok"]


async def test_the_guard_and_the_page(letter_state, ctx):
    asked = await query_record(ctx, "buys", "SELECT COUNT(*) AS n FROM people WHERE week_start='2026-12-20' AND action='BUY' AND source='chosen'")
    bars = await query_record(ctx, "who bought", "SELECT temperament AS who, SUM(action='BUY') AS n FROM people GROUP BY 1")
    ids = [(await draw_picture(ctx, f"Claim {i}", "Purchases.", [bars["evidence"]], BARS)).return_value["picture"] for i in range(3)]
    e, n = asked["evidence"], asked["rows"][0][0]
    said = await query_record(ctx, "a journal", "SELECT journal FROM people WHERE journal LIKE '%.%' AND n_named=0 AND date='2026-12-21' LIMIT 1")
    line = " ".join(said["rows"][0][0].split()[:8])
    body = f"The crowd chose to buy {n} times [{e}]. " + "It sat still on the other days of this quiet week. " * 7
    output = LetterOutput(shape="one_page", finding="f", mechanism="inertia", behaviour="inaction_and_patience", title="The crowd mostly sat still", dek=f"{n} purchases [{e}].",
                          hero=ids[0], parts=[{"heading": "Little happened", "paragraphs": [body, body], "pictures": ids[1:],
                                               "quote": {"words": line, "who": "A trader, 21 December", "evidence": said["evidence"]}}],
                          market=[{"value": str(n), "label": "purchases", "evidence": [e]}] * 3, watch=["Does the crowd trade more?"])
    assert letter_problems(letter_state, output) == ["call challenge with your finding first"]
    letter_state.challenges.append({"verdict": "holds"})
    assert letter_problems(letter_state, output) == []
    wrong = output.model_copy(update={"title": "FOMO-03 moved 999 people"})
    told = " ".join(letter_problems(letter_state, wrong))
    assert "999" in told and "by code" in told
    letter_state.earlier_letters = [{"behaviour": "social_influence", "shape": "the_test"}, {"behaviour": "loss_and_risk", "shape": "one_page"}]
    assert letter_problems(letter_state, output) == []
    again = output.model_copy(update={"behaviour": "loss_and_risk", "shape": "the_test"})
    told = " ".join(letter_problems(letter_state, again))
    assert "last two weeks" in told and "another shape" in told
    page = render_page(assemble(output), letter_state, number=7)
    assert page.count('class="narrow"') == 3 and "Little happened" in page and not has_persona_code(page)


def test_headlines_on_one_story_count_as_one_theme():
    scare = ["Bitcoin falls as AI encryption fears spread", "AI could crack encryption, NSA warns", "Encryption fears hit Bitcoin",
             "AI threat to encryption sinks Bitcoin", "Fears AI will crack Bitcoin's encryption"]
    other = [f"Bitcoin {w} outlook" for w in ("miner", "halving", "wallet", "treasury", "custody")]
    top = themes(scare + other)[0]
    assert {"ai", "encryption"} <= set(top["words"]) and top["titles"] == 5 and top["share"] == 0.5


async def test_the_record_holds_the_press_the_paper_and_what_people_cited(letter_state):
    press = [{"published_at": f"2026-12-{d}T08:00:00+00:00", "outlet": "CNBC", "title": "t", "on_story": 1} for d in (26, 27)]
    paper = {"2026-12-26": {"digest": {"front_page": "Long text"}, "headlines": {"front_page": {"headline": "H", "deck": "D"}}}}
    record = Record({"bitcoin": letter_state.days}, end=END, press=press, papers=paper)
    assert record.query("SELECT COUNT(*) n FROM press")[1] == [{"n": 1}]
    assert record.query("SELECT headline, text FROM paper")[1] == [{"headline": "H", "text": "Long text"}]
    assert record.query("SELECT COUNT(*) n FROM cited WHERE source LIKE 'my_pages.%'")[1][0]["n"] > 100
