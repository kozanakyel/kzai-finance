"""The weekly letter without a model: the SQL record, the scan, the pictures, the checks and the page."""
from __future__ import annotations

import asyncio
import json
import os
from pathlib import Path
from datetime import date, timedelta

import pytest
from pydantic_ai import ToolReturn

from app.agents.guards.letter import event_problems, letter_problems, repeat_notes, repeat_problems, story_problems
from app.agents.letter.types import LetterOutput, assemble
from app.charts import picture
from app.crowd.record import Record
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
    folder = os.getenv("KIRKE_WEEKLY_FIXTURES")
    stored = ([json.loads(p.read_text()) for p in sorted(Path(folder).glob("????-??-??.json"))]
              if folder else await days_of(run_state))
    days = [d for d in stored if d["run"]["simulation_date"] <= str(END)]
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
    tables = set()
    record.query("select people.person, market.close from people join market using(date)", tables=tables)
    assert tables == {"people", "market"}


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
    bad = await draw_picture(ctx, "Purchases", "$987654321 bought", [asked["evidence"]], BARS)
    assert bad["ok"] is False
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
    ids = [(await draw_picture(ctx, "Claim " + chr(65 + i), "Purchases.", [bars["evidence"]], BARS)).return_value["picture"] for i in range(3)]
    e, n = asked["evidence"], asked["rows"][0][0]
    said = await query_record(ctx, "a journal", "SELECT journal FROM people WHERE journal LIKE '%.%' AND n_named=0 AND date='2026-12-21' LIMIT 1")
    line = " ".join(said["rows"][0][0].split()[:8])
    body = f"The crowd chose to buy {n} times [{e}]. " + "It sat still on the other days of this quiet week. " * 7
    output = LetterOutput(shape="one_page", finding="f", mechanism="inertia", behaviour="inaction_and_patience", title="The crowd mostly sat still", summary=["It was quiet.", "The crowd waited.", "Nobody knows why."], dek=f"{n} purchases [{e}].",
                          hero=ids[0], parts=[{"heading": "Little happened", "paragraphs": [body, body], "pictures": ids[1:],
                                               "quote": {"words": line, "who": "A trader, 21 December", "evidence": said["evidence"]}}],
                          market=[{"value": str(n), "label": "purchases", "evidence": [e]}] * 3, watch=["Does the crowd trade more?"])
    assert letter_problems(letter_state, output) == ["call challenge with your finding first"]
    letter_state.challenges.append({"verdict": "holds"})
    assert letter_problems(letter_state, output) == []
    for title, error in (("Orders sold them out", "partial"), ("They copied the act", "imitation")):
        assert any(error in msg for msg in letter_problems(letter_state, output.model_copy(update={"title": title})))
    from app.documents.pdf import print_pdf
    from app.documents.render import find_problems
    annotated = assemble(output.model_copy(update={"market_scene": f"Weekly context [{e}]."}))
    html = render_page(annotated, letter_state, number=7)
    assert "Weekly context" in html and "Net buying" in html and "Behavioural Finance Research Letter" in html
    assert "Weekly context" not in render_page(assemble(output), letter_state, number=7)
    bad = annotated.model_copy(update={"market_scene": "Unknown [E999999]."})
    assert any("market scene" in s for s in find_problems(bad, letter_state))
    # No font network access in an offline replay.
    offline = "\n".join(line for line in html.splitlines() if "fonts.googleapis.com" not in line)
    assert (await print_pdf(offline)).startswith(b"%PDF")
    wrong = output.model_copy(update={"title": "FOMO-03 moved 999 people"})
    told = " ".join(letter_problems(letter_state, wrong))
    assert "999" in told and "by code" in told
    letter_state.earlier_letters = [{"behaviour": "social_influence", "shape": "the_test"}, {"behaviour": "loss_and_risk", "shape": "one_page"}]
    assert letter_problems(letter_state, output) == []
    again = output.model_copy(update={"behaviour": "loss_and_risk", "shape": "the_test"})
    assert len(repeat_notes(letter_state, again)) == 2
    assert not repeat_problems(letter_state, again)
    letter_state.earlier_letters[0]["finding"] = output.finding
    assert repeat_problems(letter_state, again)
    letter_state.earlier_letters = [{"behaviour": "loss_and_risk", "shape": "one_page", "week_end": "2026-12-19"}]
    assert "last week's letter" in repeat_problems(letter_state, again)[0]
    letter_state.earlier_letters[0]["week_end"] = "2026-12-12"                       # two weeks back: free again
    assert not repeat_problems(letter_state, again)
    assert any("question" in p for p in letter_problems(letter_state, output.model_copy(update={"title": "Did the crowd sit still?"})))
    letter_state.challenges.append({"finding": "old", "verdict": "holds_if_narrowed", "fair_wording": "narrow"})
    assert any("fair_wording" in issue for issue in letter_problems(letter_state, output))
    for shape in ("the_test", "who_moved_whom", "reconstruction"):
        html = render_page(assemble(output.model_copy(update={"shape": shape})), letter_state, number=7)
        hero = html.index('<figure class="picture hero">')
        assert (html.index("<blockquote>") < hero) == (shape == "who_moved_whom")
        assert (html.index("Little happened") < hero) == (shape == "the_test")
        assert html.count("<blockquote>") == html.count("Little happened") == 1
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


async def test_editorial_context_and_credit(letter_state):
    from app.tools.letter import _query_datum
    from app.workflows.agentic.weekly.letter import letter_task
    from app.evidence.log import Datum

    press = [{"published_at": "2026-12-26T10:30:00Z", "title": "Example", "outlet": "Example", "on_story": 1}]
    letter_state.record = Record({"bitcoin": letter_state.days}, end=END, press=press)
    letter_state.story = Datum("test", None, {"level": "notable", "n_titles": 1, "items": press})
    task = await letter_task(letter_state, [])
    assert '"level": "notable"' in task and '"titles": 1' in task and '"days": 7' in task
    assert '"titles": 0, "theme_titles": null' in task
    for sql in ['SELECT count(*) FROM "press"', 'WITH p AS (SELECT * FROM press) SELECT count(*) FROM p']:
        assert _query_datum(letter_state, sql, "test").source == "Google News Bitcoin headlines"
    mixed = _query_datum(letter_state, "SELECT * FROM paper JOIN press USING(date)", "test")
    assert "Google News" in mixed.source and "KZAI" in mixed.source and "Binance" not in mixed.source
    letter_state.story = None
    assert '"press": null' in await letter_task(letter_state, [])


def test_quotes_require_matching_day_coin_section_and_text():
    raw = {"run": {"simulation_date": str(END)}, "people": [
        {"code": "A", "evidence": [{"source": "my_pages.news", "quote": q} for q in ["Rates", " ", "Missing"]]},
        {"code": "B", "evidence": [{"source": "my_pages.other", "quote": "rates"}]}]}
    record = Record({"bitcoin": [raw], "ethereum": [raw]}, end=END,
                    papers={str(END): {"digest": {"news": "Higher rates today"}},
                            "2026-12-25": {"digest": {"other": "Rates"}}})
    assert record.query("SELECT person FROM verified_quotes")[1] == [{"person": "A"}]
    assert record.query("SELECT DISTINCT source FROM people")[1] == [{"source": None}]


async def test_shock_and_reentry_are_different_questions(letter_state):
    record = letter_state.record
    shock = record.query("""SELECT chosen_buy_usd - chosen_sell_usd chosen_net,
                            order_buy_usd - order_sell_usd automatic_net
                            FROM days WHERE date='2026-12-03' AND coin='BTC'""")[1][0]
    assert shock == pytest.approx({"chosen_net": 16824.85, "automatic_net": -161140.54}, abs=.01)
    returns = record.query("""SELECT count(DISTINCT person) people, count(*) buys,
                              sum(buy_usd) amount, sum(buy_close > sale_close) higher
                              FROM returns_after_sale WHERE coin='BTC' AND week_start='2026-12-20'""")[1][0]
    assert returns == pytest.approx({"people": 3, "buys": 4, "amount": 100393, "higher": 4}, abs=.01)


async def test_weekly_entry_builds_letter_before_model(letter_state, monkeypatch):
    from unittest.mock import AsyncMock

    from app.workflows.agentic.weekly import flow, letter

    monkeypatch.setattr(letter, "open_run", AsyncMock(return_value=letter_state))
    monkeypatch.setattr(letter, "load_record", AsyncMock(return_value=letter_state.record))
    monkeypatch.setattr(letter, "_earlier_letters", AsyncMock(return_value=[]))
    monkeypatch.setattr(flow, "previous_watch", AsyncMock(return_value=(7, ["Check purchases"])))

    async def local_execute(state, task, *, write):
        return await write(state, task)

    monkeypatch.setattr(letter, "execute", local_execute)
    writer = AsyncMock(return_value=({}, None))
    monkeypatch.setattr(letter, "run_letter", writer)
    await flow.run_weekly(letter_state.window_start, END, form="letter")
    writer.assert_awaited_once()
    task = writer.await_args.args[1]
    assert "Check purchases" in task and "verified_quotes" in task
    assert '"returning_people": 3' in task and '"later_purchases": 4' in task


def test_weekly_retry_binding_is_scoped_to_sonnet_letter_roles():
    from app.infra.llm.models import Role

    for name in ("letter", "sceptic"):
        config = Role(name=name, model="anthropic:claude-sonnet-5-6").settings()
        assert config["anthropic_thinking"]["block_binding"]["prefix_mismatch_behavior"] == "drop_block"
    for name, model in (("letter", "anthropic:claude-sonnet-5-5"), ("lead", "anthropic:claude-sonnet-5-6")):
        assert "anthropic_thinking" not in Role(name=name, model=model).settings()


def test_market_panel_preserves_missing_days_and_signed_flows():
    from app.documents.weekly_market import market_panel

    def day(offset):
        return {"run": {"simulation_date": str(END - timedelta(days=offset)), "close": 42},
                "flow_split": {"own": {"buy_usd": 80, "sell_usd": 30},
                               "automatic": {"buy_usd": 10, "sell_usd": 110}}}

    rows = market_panel([day(0), day(2), day(-1)], END - timedelta(days=6), END)
    assert len(rows) == 7 and rows[6]["day"] == "26"
    assert rows[5]["close"] is None and rows[5]["bars"][0]["height"] is None
    assert rows[6]["y"] == rows[4]["y"] == 68
    assert rows[6]["own"] == 50 and rows[6]["automatic"] == -100
    assert rows[6]["bars"][0]["top"] < 190 and rows[6]["bars"][1]["top"] == 190
    assert market_panel([], END - timedelta(days=6), END) == []


async def test_scheduled_weekly_defaults_to_letter(monkeypatch):
    from datetime import datetime, timezone
    from unittest.mock import AsyncMock

    from app.workflows.agentic.weekly import flow, letter

    draft = AsyncMock(return_value={"draft": True})
    monkeypatch.setattr(letter, "run_weekly_letter", draft)
    monkeypatch.setattr(flow, "execute", AsyncMock(side_effect=AssertionError("unexpected classic path")))
    assert flow.settings.weekly_form == "letter"
    assert await flow.run_if_due(datetime(2026, 12, 27, 2, tzinfo=timezone.utc)) is None
    assert await flow.run_if_due(datetime(2026, 12, 27, 3, tzinfo=timezone.utc)) == {"draft": True}
    draft.assert_awaited_once_with(date(2026, 12, 20), END, instructions=None, store=None)


async def test_a_dominant_story_leads_the_letter_and_marks_the_chart(letter_state):
    from types import SimpleNamespace

    from app.crowd.brief import reading
    from app.documents.types import NewsEvent
    from app.documents.weekly_market import market_panel
    from app.evidence.log import Datum
    from app.workflows.agentic.weekly.letter import letter_task

    press = [{"published_at": "2026-12-22T10:30:00Z", "title": t, "outlet": "Example", "on_story": 1}
             for t in ("Quantum fears hit encryption", "Encryption and quantum fears ease")]
    letter_state.record = Record({"bitcoin": letter_state.days}, end=END, press=press)
    story = {"level": "dominant", "n_titles": 2, "items": press, "themes": [{"words": ["quantum", "encryption"], "titles": 2, "share": 1.0}]}
    letter_state.story = Datum("test", None, story, kind="news.week_story")
    rows = {r["word"]: r for r in reading(letter_state).data["rows"]}
    assert rows["quantum"]["headlines"] == 2
    assert any(r["person_days"] > rows["quantum"]["person_days"] and r["headlines"] == 0 for r in rows.values())
    assert "One story led the headlines" in await letter_task(letter_state, [])

    def letter(title, dek, told, events=()):
        part = SimpleNamespace(heading="What happened", paragraphs=[told])
        return SimpleNamespace(title=title, dek=dek, parts=[part], events=list(events), shape="reconstruction")

    counted = letter("The crowd bought again", "They bought.", "Orders sold.")
    assert len(story_problems(letter_state, counted)) == 2
    told = letter("The press feared quantum. The crowd watched the Fed", "Encryption led the headlines.", "Quantum fears about encryption spread.")
    assert story_problems(letter_state, told) == []
    letter_state.story = Datum("test", None, {**story, "level": "routine"})
    assert story_problems(letter_state, counted) == []

    filed = await letter_state.log.add(Datum("press", None, {"rows": [{"date": "2026-12-22", "title": press[0]["title"]}]}, kind="news.record"))
    good = NewsEvent(date="2026-12-22", what="Quantum fears hit encryption (Example)", evidence=filed.key)
    assert event_problems(letter_state, letter("", "", "", [good])) == []
    for bad in (good.model_copy(update={"date": "2026-12-23"}), good.model_copy(update={"date": "2026-11-01"})):
        assert event_problems(letter_state, letter("", "", "", [bad]))
    panel = market_panel(letter_state.days, letter_state.window_start, END, [good])
    assert [r["marks"] for r in panel] == [[], [], [1], [], [], [], []]


def test_reasons_join_everything_a_person_gave():
    raw = {"run": {"simulation_date": str(END)}, "people": [
        {"code": "A", "journal": "I waited.", "read_note": "The Fed.", "evidence": [{"source": "my_pages.news", "quote": "Quantum scare"}]},
        {"code": "B", "asleep": True}]}
    rows = Record({"bitcoin": [raw]}, end=END).query("SELECT person, words FROM reasons")[1]
    assert [r["person"] for r in rows] == ["A"] and all(w in rows[0]["words"] for w in ("waited", "The Fed.", "Quantum scare"))
