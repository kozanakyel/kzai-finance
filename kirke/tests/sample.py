"""A report built without a model: the plan and the wording are written here by hand, every
number and every evidence row is real (collected from the live sources by the desk's own code).

It lets the collecting, the arithmetic, the charts, the validator and the three-page layout be
tested for free. The wording follows the plan's mock-up for 9 to 13 November 2026.
"""
from __future__ import annotations

from datetime import date, timedelta

from desk.infra.db.models import Request, Subscriber
from desk.infra.db.session import session
from desk.infra.llm.models import RunCost
from desk.intake.service import ask
from desk.pipeline import collect as shell
from desk.pipeline.run import open_report, prepare
from desk.pipeline.state import ReportRun
from desk.report.draft import (ChartSlot, Claim, Classification, Finding, NewsItem, ReportDraft, ReportPlan,
                               SimilarDaysPlan)

QUESTION = "BTC fell 10% in a week. Did the crowd panic?"
FOCUS = date(2026, 11, 13)


def sample_plan() -> ReportPlan:
    return ReportPlan(focus_day=FOCUS, window_start=date(2026, 11, 9), window_end=FOCUS, newspaper_days=[FOCUS],
                      similar_days=SimilarDaysPlan(max_change_7d_pct=-8, max_rsi=30),
                      charts=["said_vs_did", "net_flow", "flow_by_temperament"])


async def sample_run(email: str = "owner@example.test", lang: str = "en") -> tuple[ReportRun, str, str]:
    """A request taken through intake, opened, prepared and collected with the sample plan."""
    request = await ask(email, QUESTION, lang, owner=True)
    report_id, question, lang, code, token = await open_report(request.id)
    classification = Classification(language="en", question_type="event", in_scope=True)
    run = await prepare(report_id, question, lang, classification, RunCost())
    assert not shell.check_plan(run, sample_plan())
    await shell.collect(run, sample_plan())
    return run, code, token


def sample_draft(run: ReportRun) -> ReportDraft:
    """The mock-up's wording, citing this run's own evidence rows."""
    e = {name: filed.key for name, filed in run.pack.items()}
    day, svd, traces, similar = e[f"kzai_day:{FOCUS}"], e["said_vs_did"], e["traces"], e["similar_days"]
    paper = e[f"kzai_newspaper:{FOCUS}"]
    return ReportDraft(
        title="Selling stopped on the worst day: 36 read it bearish, 2 sold",
        short_answer=(f"No. KZAI's simulated crowd was a net seller on three days, 9 to 12 Nov [{e['net_flow']}]. "
                      f"On 13 Nov, when BTC fell 4.9%, only two of 38 sold and three bought [{day}]. "
                      f"No stop-loss fired and nobody copied anyone [{traces}]. "
                      "The record shows waiting, not panic selling."),
        findings=[Finding(value="36 / 38", label="read it bearish", note="13 Nov", evidence=[svd]),
                  Finding(value="2", label="people sold", note="3 bought, 33 held", evidence=[day]),
                  Finding(value="0", label="stops, 0 copies", note="neither was seen", evidence=[traces])],
        price_chart_title="The crowd sold early in the fall, then stopped",
        reading_changes_if="more than 10 people sell in a day again, or stop-loss orders fire.",
        crowd_charts=[ChartSlot(chart="said_vs_did", title="Many read it bearish, few sold"),
                      ChartSlot(chart="net_flow", title="Money left on three of five days")],
        traces_note=f"Two sellers: a cautious and a methodical investor [{traces}].",
        similar_days_note=(f"One day meets it, 14 Nov; its next week is not on record yet [{similar}]. "
                           "A small sample."),
        news=[NewsItem(headline="ETF outflows and an MSCI decision push BTC to a 3-month low",
                       source="KZAI newspaper · coin desk", published=FOCUS, evidence=paper),
              NewsItem(headline="Leverage flush: $1.64bn liquidated",
                       source="KZAI newspaper · market analysis", published=FOCUS, evidence=paper),
              NewsItem(headline="$69,000 breaks and forced long liquidations speed up",
                       source="KZAI newspaper · technical", published=FOCUS, evidence=paper)],
        falsifiers=["More than 10 sellers in a day: the waiting is over.",
                    "Stop-loss orders fire together: the selling comes from rules.",
                    "Large cash wallets start buying: the reading turns to recovery."],
        claims=[Claim(text="In KZAI's simulated crowd no day before 21 Nov has more than 10 sellers.",
                      due_at=run.today + timedelta(days=7))],
    )


async def subscriber_of(request_id: int) -> Subscriber:
    async with session() as db:
        request = await db.get(Request, request_id)
        return await db.get(Subscriber, request.subscriber_id)


def longest_draft(run: ReportRun) -> ReportDraft:
    """The sample draft with every text stretched to its limit, the two tallest charts and as
    many different sources as the template allows: the fullest pages a valid draft can make."""
    from desk.report.limits import LIMITS, MAX_SOURCES

    def fill(text: str, name: str, marker: str = "") -> str:
        room = LIMITS[name] - len(text)
        words = ("the crowd waited and selling eased " * 20)[:max(room - 1, 0)].rstrip()
        return f"{text} {words}".strip()[:LIMITS[name]] + marker

    draft = sample_draft(run)
    from desk.agents.validator import page_cited

    page = page_cited(draft, run) | {run.charts["flow_by_temperament"][1].id}
    ids = ([f"E{i}" for i in sorted(page)] + [f.key for f in run.log.rows.values() if f.id not in page])[:MAX_SOURCES]
    marker = " " + "".join(f"[{i}]" for i in ids[6:])
    draft.title = fill(draft.title, "title")
    draft.reframed_note = fill("The question asked for advice; this shows the record of similar decisions.", "reframed_note")
    draft.short_answer = fill("No.", "short_answer", marker)
    draft.price_chart_title = fill(draft.price_chart_title, "price_chart_title")
    draft.reading_changes_if = fill(draft.reading_changes_if, "reading_changes_if")
    draft.traces_note = fill("Sellers were cautious and methodical.", "traces_note", f" [{ids[0]}]")
    draft.similar_days_note = fill("No day meets the condition.", "similar_days_note", f" [{ids[1]}]")
    draft.crowd_charts = [ChartSlot(chart="said_vs_did", title=fill("Many read it bearish", "crowd_charts.title")),
                          ChartSlot(chart="flow_by_temperament", title=fill("Selling came from FOMO traders", "crowd_charts.title"))]
    for i, finding in enumerate(draft.findings):
        finding.value, finding.label, finding.note = "36 / 38 %", fill("read", "findings.label"), fill("13", "findings.note")
        finding.evidence = ids[i * 2:(i + 1) * 2]
    for item in draft.news:
        item.headline, item.source = fill(item.headline, "news.headline"), fill(item.source, "news.source")
    draft.falsifiers = [fill(text, "falsifiers") for text in draft.falsifiers]
    return draft
