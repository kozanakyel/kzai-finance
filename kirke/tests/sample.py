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

QUESTION = "BTC bir haftada %10 düştü. Kalabalık panikledi mi?"
FOCUS = date(2026, 11, 13)


def sample_plan() -> ReportPlan:
    return ReportPlan(focus_day=FOCUS, window_start=date(2026, 11, 9), window_end=FOCUS, newspaper_days=[FOCUS],
                      similar_days=SimilarDaysPlan(max_change_7d_pct=-8, max_rsi=30),
                      charts=["said_vs_did", "net_flow", "flow_by_temperament"])


async def sample_run(email: str = "owner@example.test", lang: str = "tr") -> tuple[ReportRun, str, str]:
    """A request taken through intake, opened, prepared and collected with the sample plan."""
    request = await ask(email, QUESTION, lang, owner=True)
    report_id, question, lang, code, token = await open_report(request.id)
    classification = Classification(language="tr", question_type="event", in_scope=True)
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
        title="En sert günde satış durdu: 36 kişi düşüş okudu, ikisi sattı",
        short_answer=(f"Hayır. KZAI'nin simüle kalabalığı 9–12 Kasım'da üç gün net satıcıydı [{e['net_flow']}]. "
                      f"BTC'nin %4,9 düştüğü 13 Kasım'da ise 38 kişiden yalnız ikisi sattı, üçü aldı [{day}]. "
                      f"Zarar-kes tetiklenmedi, kimse kimseyi taklit etmedi [{traces}]. "
                      "Kayıtta görünen bir bekleyiş; panik satışı değil."),
        findings=[Finding(value="36 / 38", label="günü düşüş okudu", note="13 Kasım", evidence=[svd]),
                  Finding(value="2", label="kişi sattı", note="3 aldı, 33 bekledi", evidence=[day]),
                  Finding(value="0", label="zarar-kes, 0 taklit", note="ikisi de görülmedi", evidence=[traces])],
        price_chart_title="Kalabalık düşüşün ilk günlerinde sattı, dipte durdu",
        reading_changes_if="satıcı sayısı yeniden 10'u geçerse ya da zarar-kes emirleri tetiklenirse.",
        crowd_charts=[ChartSlot(chart="said_vs_did", title="Düşüş okuyan çok, satan az"),
                      ChartSlot(chart="net_flow", title="Para beş günün üçünde çıktı")],
        traces_note=f"Satan iki kişi: bir temkinli, bir metodik yatırımcı [{traces}].",
        similar_days_note=(f"Koşulu sağlayan tek gün 14 Kasım; sonraki haftası henüz kayıtta değil [{similar}]. "
                           "Örnek küçük; bu kutu kayıt büyüdükçe anlam kazanır."),
        news=[NewsItem(headline="ETF çıkışları ve MSCI kararıyla BTC üç ayın en düşüğünde",
                       source="KZAI gazetesi · coin masası", published=FOCUS, evidence=paper),
              NewsItem(headline="Kaldıraç temizliği: 1,64 milyar $'lık tasfiye",
                       source="KZAI gazetesi · piyasa analizi", published=FOCUS, evidence=paper),
              NewsItem(headline="69.000 $ kırıldı, zorunlu uzun tasfiyeler hızlandı",
                       source="KZAI gazetesi · teknik", published=FOCUS, evidence=paper)],
        falsifiers=["Satıcı sayısı yeniden 10'u geçerse: bekleyiş bitmiş demektir.",
                    "Zarar-kes emirleri topluca tetiklenirse: satış kuraldan gelir.",
                    "Nakitteki büyük cüzdanlar alıma geçerse: okuma toparlanmaya döner."],
        claims=[Claim(text="KZAI'nin simüle kalabalığında bir günde satan kişi sayısı 21 Kasım'a kadar 10'u geçmez.",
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
        words = ("kalabalık bekledi ve satış azaldı " * 20)[:max(room - 1, 0)].rstrip()
        return f"{text} {words}".strip()[:LIMITS[name]] + marker

    draft = sample_draft(run)
    from desk.agents.validator import page_cited

    page = page_cited(draft, run) | {run.charts["flow_by_temperament"][1].id}
    ids = ([f"E{i}" for i in sorted(page)] + [f.key for f in run.log.rows.values() if f.id not in page])[:MAX_SOURCES]
    marker = " " + "".join(f"[{i}]" for i in ids[6:])
    draft.title = fill(draft.title, "title")
    draft.reframed_note = fill("Soru bir öneri istiyordu; rapor kayıttaki benzer kararları gösterir.", "reframed_note")
    draft.short_answer = fill("Hayır.", "short_answer", marker)
    draft.price_chart_title = fill(draft.price_chart_title, "price_chart_title")
    draft.reading_changes_if = fill(draft.reading_changes_if, "reading_changes_if")
    draft.traces_note = fill("Satanlar temkinli ve metodik.", "traces_note", f" [{ids[0]}]")
    draft.similar_days_note = fill("Koşulu sağlayan gün yok.", "similar_days_note", f" [{ids[1]}]")
    draft.crowd_charts = [ChartSlot(chart="said_vs_did", title=fill("Düşüş okuyan çok", "crowd_charts.title")),
                          ChartSlot(chart="flow_by_temperament", title=fill("Satış FOMO'culardan", "crowd_charts.title"))]
    for i, finding in enumerate(draft.findings):
        finding.value, finding.label, finding.note = "36 / 38 %", fill("günü", "findings.label"), fill("13", "findings.note")
        finding.evidence = ids[i * 2:(i + 1) * 2]
    for item in draft.news:
        item.headline, item.source = fill(item.headline, "news.headline"), fill(item.source, "news.source")
    draft.falsifiers = [fill(text, "falsifiers") for text in draft.falsifiers]
    return draft
