"""The page, the PDF and the mails, from publications whose evidence is filed in a real run."""
from __future__ import annotations

import re
from datetime import date

import pytest

from app.charts.theme import SEA, finish, new_figure
from app.documents.mail import answer_mail, owner_draft_mail
from app.documents.pdf import page_count, print_pdf
from app.documents.render import find_problems, plain, render_page, week_of
from app.documents.types import ChartRef, KeyNumber, Publication, Section
from app.agents.desks.types import DeskReport, Finding
from app.evidence.log import Datum

DAYS = [{"run": {"simulation_date": f"2026-11-{d:02d}", "mode": "live" if d >= 8 else "replay", "n_personas": 38}}
        for d in range(1, 15)]


@pytest.fixture
async def run(run_state):
    """A run with a crowd row, two market rows and one drawn chart; returns the state and the row keys."""
    crowd = await run_state.log.add(Datum("KZAI record · the crowd day by day", "https://kzai.org/record", {"days": 7},
                                          kind="kzai.days"))
    market = await run_state.log.add(Datum("CoinMetrics", "https://charts.coinmetrics.io/network-data/", {"mvrv": 1.188},
                                           kind="onchain.mvrv"))
    flows = await run_state.log.add(Datum("bitcoin-data.com", "https://api.bitcoin-data.com/v1/etf-flow-btc",
                                          {"series": [1, -2]}, kind="flows.etf_flows"))
    chart_row = await run_state.log.add(Datum("bitcoin-data.com, charted by Kirke", None, {"series": [1, -2]},
                                              kind="chart.etf_flows"))
    figure, axes = new_figure(2.0)
    axes.bar(range(6), [3, -2, 4, -5, 2, -1], color=SEA)
    image = finish(figure, "etf_flows")
    run_state.charts["c1"] = ChartRef(id="c1", kind="etf_flows", title="Money left the ETFs in six straight sessions",
                                      reading="A bar below the line is a day of outflow.", evidence=chart_row.key)
    run_state.chart_svgs["c1"] = image.svg
    run_state.days = DAYS
    return run_state, {"crowd": crowd.key, "market": market.key, "flows": flows.key, "chart": chart_row.key}


def weekly(k: dict[str, str]) -> Publication:
    return Publication(
        tier="weekly_issue", title="Stop-loss orders did the selling",
        dek=f"The simulated crowd sold $746,259 and 94% of it came from stop-loss orders [{k['crowd']}].",
        key_numbers=[KeyNumber(value="94%", label="of selling by stop-loss order", note="20 orders", evidence=[k["crowd"]]),
                     KeyNumber(value="1.188", label="MVRV", note="1.404 a week earlier", evidence=[k["market"]])],
        sections=[Section(id="s1", kicker="The crowd", side="crowd", title="The selling was orders, not decisions",
                          paragraphs=[f"Stop-loss orders sold **$704,311** [{k['crowd']}].", "Nobody chose to sell."],
                          pull_quote=f"“My stop fired.” A cautious investor, 9 Nov [{k['crowd']}]"),
                  Section(id="s2", kicker="Market · flows", side="market", title="ETFs lost money six sessions in a row",
                          paragraphs=[f"Outflows ran six sessions [{k['flows']}].", f"MVRV fell to 1.188 [{k['market']}][{k['flows']}]."],
                          charts=["c1"])],
        watch=[f"If the 20-session ETF flow falls below the June low [{k['flows']}]."])


async def test_weekly_issue_page(run):
    state, k = run
    state.kind = "weekly"
    html = render_page(weekly(k), state, number=2, pdf_url="https://kirkeai.org/weekly/drafts/abc/report.pdf")
    assert "Issue 2 · " in html and '<meta name="kirke:issue" content="2">' in html
    assert week_of(state.window_start, state.window_end) in html
    assert "<h1>Stop-loss orders did the selling</h1>" in html
    assert html.index("The selling was orders, not decisions") < html.index("ETFs lost money six sessions in a row")
    assert '<p class="kicker crowd">The crowd</p>' in html and '<p class="kicker market">Market · flows</p>' in html
    assert "<strong>$704,311</strong>" in html and "What to watch next week" in html
    assert "[E" not in html, "every citation became a mark"
    # numbered in order of first use: the dek cites the crowd row first
    assert '<a href="#src1" class="crowd">1</a>' in html and '<a href="#src2" class="market">2</a>' in html
    sources = re.findall(r'<li id="src(\d+)" class="(crowd|market)"><b>\d+</b><span>(.*?)</span><i>(.*?)</i></li>', html)
    assert [(n, side) for n, side, *_ in sources] == [("1", "crowd"), ("2", "market"), ("3", "market"), ("4", "market")]
    assert 'href="https://charts.coinmetrics.io/network-data/"' in sources[1][2]
    assert "href" not in sources[2][2], "an API address is shown, not linked"
    assert sources[0][3].endswith("UTC")
    # the chart sits in its section: title above, reading line below, then its source with a mark
    chart = html[html.index("<figure>"):html.index("</figure>")]
    assert chart.index("Money left the ETFs") < chart.index("<svg") < chart.index("A bar below the line") < chart.index("Source: bitcoin-data.com.")
    assert '<a href="#src4" class="market">4</a>' in chart
    assert html.index("Outflows ran six sessions") < html.index("<figure>") < html.index("MVRV fell to 1.188")
    assert "not investment advice" in html and "simulation" in html and "7 of them live" in html
    assert 'href="https://kirkeai.org/weekly/drafts/abc/report.pdf"' in html and "@page" in html


async def test_report_page(run):
    state, k = run
    state.question = "BTC fell 13% in a week. Did the crowd panic?"
    pub = weekly(k).model_copy(update={"tier": "medium_report", "answer": f"Mostly no [{k['crowd']}].",
                                       "reframed_note": "You asked whether to sell; this shows what the crowd did."})
    html = render_page(pub, state, pdf_url="https://kirkeai.org/a/p7m2x9kd/s/report.pdf")
    assert '<article class="sheet report">' in html and "Issue" not in html.split("<body>")[1].split("</header>")[0]
    assert "“BTC fell 13% in a week. Did the crowd panic?”" in html and "You asked whether to sell" in html
    assert "In short" in html and "What would change this reading" in html and "Report · " in html


async def test_short_page(run):
    state, k = run
    state.question = "Did the crowd panic?"
    pub = Publication(tier="short_answer", title="Orders, not people, did the selling", dek="KZAI's simulated crowd, one week.",
                      answer=f"Mostly no: 94% of the selling was stop-loss orders [{k['crowd']}].\n\nIt is a record, not advice.")
    html = render_page(pub, state)
    assert '<article class="sheet short">' in html and 'class="strip' not in html and "<figure>" not in html
    assert '<section class="answer"><p>Mostly no: 94% of the selling was stop-loss orders<sup class="src">' in html
    assert "<p>It is a record, not advice.</p>" in html and 'id="src1"' in html and 'id="src2"' not in html


async def test_find_problems_names_each_kind(run):
    state, k = run
    assert find_problems(weekly(k), state) == []
    bad = Publication(
        tier="short_answer", title="A" * 91, dek="Fine [E999999].", answer="word " * 151,
        key_numbers=[KeyNumber(value="7", label="days", evidence=["E999998"])],
        sections=[Section(id="s1", title="Nothing cited", paragraphs=["The crowd waited.", "  "]),
                  Section(id="s2", title="Cites", paragraphs=[f"Up 3% [{k['market']}]."], charts=["c9"])])
    problems = find_problems(bad, state)
    expected = ["the title is 91 characters", "the dek cites E999999, which is not in this run's evidence",
                "the key number 7 (days) has no evidence in this run", "section s1, paragraph 2 is empty",
                "section s1 cites nothing", "section s2 places chart c9, which was not drawn in this run",
                "the short answer is 151 words"]
    for text in expected:
        assert any(p.startswith(text) for p in problems), (text, problems)
    assert len(problems) == len(expected)


def test_plain_text_and_the_week():
    assert plain("Up **3%** [E1, E2][E3] on the *week* [E4].") == "Up 3% on the week."
    assert week_of(date(2026, 11, 8), date(2026, 11, 14)) == "8–14 November 2026"
    assert week_of(date(2026, 11, 29), date(2026, 12, 5)) == "29 November – 5 December 2026"
    assert week_of(date(2026, 12, 28), date(2027, 1, 3)) == "28 December 2026 – 3 January 2027"


async def test_print_pdf(run):
    state, k = run
    state.kind = "weekly"
    pdf = await print_pdf(render_page(weekly(k), state, number=2))
    assert pdf.startswith(b"%PDF") and page_count(pdf) >= 1


async def test_mails(run):
    state, k = run
    state.kind = "weekly"
    state.notes.append("Treg news search timed out once")
    state.fact_pool["crowd"] = DeskReport(desk="crowd", reading="Orders sold.", findings=[
        Finding(statement="Stop-loss orders sold 94%", as_of="2026-11-14", evidence=[k["crowd"]])])
    links = {"link": "https://kirkeai.org/weekly/drafts/abc", "pdf_link": "https://kirkeai.org/weekly/drafts/abc/report.pdf"}
    owner = owner_draft_mail(state, weekly(k), links, number=2)
    assert owner["subject"] == "Kirke: the draft of issue 2 is ready · Stop-loss orders did the selling"
    for text in ("https://kirkeai.org/weekly/drafts/abc", "report.pdf", "Treg news search timed out once", "Nothing to fix",
                 f"publish the weekly draft of run {state.run_id}", "weekly issue 2", "$0.00"):
        assert text in owner["html"], text
    assert "[E" not in owner["html"] and "publish the weekly draft" in owner["text"]

    short = Publication(tier="short_answer", title="Orders did the selling", dek="One week.",
                        answer=f"Mostly **no** [{k['crowd']}].")
    mail = answer_mail(short, "https://kirkeai.org/a/p7m2x9kd/s3", "https://kirkeai.org/unsubscribe?token=t",
                       question="Did the crowd panic?")
    assert mail["subject"] == "Your answer from Kirke: Orders did the selling"
    assert "Mostly <b>no</b>." in mail["html"] and "[E" not in mail["html"] + mail["text"]
    assert "See the sources" in mail["html"] and "unsubscribe?token=t" in mail["html"] and "report.pdf" not in mail["html"]

    report = weekly(k).model_copy(update={"tier": "medium_report"})
    mail = answer_mail(report, "https://kirkeai.org/a/p7m2x9kd/s3", "https://kirkeai.org/unsubscribe?token=t")
    assert mail["subject"] == "Your report is ready: Stop-loss orders did the selling"
    assert "The simulated crowd sold $746,259" in mail["html"] and "of selling by stop-loss order" in mail["html"]
    assert "Read the full report" in mail["html"] and "https://kirkeai.org/a/p7m2x9kd/s3/report.pdf" in mail["html"]
