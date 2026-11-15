"""One Jinja template, three outputs: the report page, the PDF printed from it, the mail summary.

Citations: the draft cites evidence as ``[E12]`` or ``"E12"``. Here each cited row gets a small
number in order of first appearance, coloured by provenance (sea blue for KZAI crowd data,
terracotta for Kirke's own research), and a line in the sources block with when it was retrieved.
"""
from __future__ import annotations

import base64
import re
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any

from jinja2 import Environment, FileSystemLoader, select_autoescape
from markupsafe import Markup, escape

from desk.evidence.log import CITATION, Filed, strip_citations
from desk.report import i18n
from desk.report.sheet import StoredReport

_HERE = Path(__file__).parent
_ENV = Environment(loader=FileSystemLoader(_HERE / "templates"), autoescape=select_autoescape(["html", "j2"]),
                   trim_blocks=True, lstrip_blocks=True)

_SOURCE_WORDS = {
    "tr": [(r"^KZAI record, computed by Kirke: (.*)$", r"KZAI kaydı · hesap: \1"),
           (r"^KZAI record, charted by Kirke: (.*)$", r"KZAI kaydı · grafik: \1"),
           (r"^KZAI story (\S+), counted by Kirke$", r"KZAI gün hikâyesi \1 · sayım"),
           (r"^KZAI day (\S+)$", r"KZAI günü \1"), (r"^KZAI story (\S+)$", r"KZAI gün hikâyesi \1"),
           (r"^KZAI newspaper (\S+)$", r"KZAI gazetesi \1"), (r"^KZAI messages (\S+)$", r"KZAI mesajları \1"),
           (r"^KZAI tool-calls (\S+)$", r"KZAI araç çağrıları \1"), (r"^KZAI latest$", "KZAI son gün"),
           (r"^KZAI record$", "KZAI kaydı"), (r"^KZAI people$", "KZAI kalabalığı"),
           (r"^KZAI record: calendar$", "KZAI kaydı · gün takvimi"),
           (r"^Web search via Treg( \(news\))?$", "Web araması"), (r"^Web page via .*$", "Web sayfası"),
           (r"^News RSS .*$", "Haber akışları (CoinDesk, The Block, Decrypt)"),
           (r"^Binance, calculated by Kirke$", "Binance · hesap"),
           (r"^Alternative.me Fear and Greed$", "Alternative.me Korku-Açgözlülük")],
    "en": [(r"^KZAI record, computed by Kirke: (.*)$", r"KZAI record · computed: \1"),
           (r"^KZAI record, charted by Kirke: (.*)$", r"KZAI record · chart: \1"),
           (r"^KZAI story (\S+), counted by Kirke$", r"KZAI story \1 · counted"),
           (r"^Binance, calculated by Kirke$", "Binance · computed"),
           (r"^Web search via Treg( \(news\))?$", "Web search"), (r"^Web page via .*$", "Web page")],
}
_NAMES = {"tr": {"said vs did": "söylenen ve yapılan", "net flow": "net akış", "flow by temperament": "mizaç bazında akış",
                 "similar days": "benzer günler", "price_verdicts": "fiyat ve kararlar", "said_vs_did": "söylenen ve yapılan",
                 "net_flow": "net akış", "flow_by_temperament": "mizaç bazında akış"},
          "en": {"price_verdicts": "price and verdicts", "said_vs_did": "said vs did", "net_flow": "net flow",
                 "flow_by_temperament": "flow by temperament"}}


def source_label(filed: Filed, lang: str) -> str:
    """The source of an evidence row as the reader sees it."""
    label = filed.source
    for pattern, replacement in _SOURCE_WORDS.get(i18n.lang_of(lang), []):
        if re.match(pattern, label):
            label = re.sub(pattern, replacement, label)
            break
    for word, local in _NAMES.get(i18n.lang_of(lang), {}).items():
        label = re.sub(rf"(?<=: ){re.escape(word)}$", local, label)
    label = re.sub(r"\d{4}-\d{2}-\d{2}", lambda m: i18n.day_month(m.group(0), lang), label)
    data = filed.data if isinstance(filed.data, dict) else {}
    if data.get("query"):
        label += f": “{data['query']}”"
    elif label.startswith(("Web sayfası", "Web page")) and filed.url:
        host = re.sub(r"^https?://(www\.)?", "", filed.url).split("/")[0]
        label += f": {host}"
    elif data.get("series_id"):
        label += f" {data['series_id']}"
    return label


def tone(filed: Filed) -> str:
    return "sea" if filed.source.startswith("KZAI") else "kir"


@dataclass
class Citations:
    """Numbers evidence rows in the order the page first cites them."""

    evidence: dict[int, Filed]
    lang: str

    def __post_init__(self) -> None:
        self.order: list[int] = []

    def number(self, evidence_id: int) -> int | None:
        if evidence_id not in self.evidence:
            return None
        if evidence_id not in self.order:
            self.order.append(evidence_id)
        return self.order.index(evidence_id) + 1

    def sup(self, ids: list[int]) -> Markup:
        marks = []
        for evidence_id in dict.fromkeys(ids):
            n = self.number(evidence_id)
            if n is not None:
                marks.append(f'<a class="{tone(self.evidence[evidence_id])}" href="#s{n}">{n}</a>')
        return Markup(f'<sup class="src">{",".join(marks)}</sup>') if marks else Markup("")

    def cite(self, text: str | None) -> Markup:
        """Prose with ``[E12]`` markers -> escaped prose with numbered source marks."""
        out, last = [], 0
        for match in re.finditer(r"\s*((?:\[E\d+\]\s*)+)", text or ""):
            out.append(escape((text or "")[last:match.start()]))
            out.append(self.sup([int(n) for n in CITATION.findall(match.group(1))]))
            last = match.end()
            if match.group(0).endswith(" ") or (last < len(text or "") and (text or "")[last].isalnum()):
                out.append(" ")
        out.append(escape((text or "")[last:]))
        return Markup("".join(str(part) for part in out))

    def sources(self) -> list[dict[str, Any]]:
        return [{"n": n, "label": source_label(self.evidence[i], self.lang), "url": self.evidence[i].url,
                 "when": i18n.stamp(self.evidence[i].retrieved_at, self.lang),
                 "tone": tone(self.evidence[i])} for n, i in enumerate(self.order, 1)]


def _ids(value: Any) -> list[int]:
    if value is None:
        return []
    values = value if isinstance(value, (list, tuple)) else [value]
    return [int(str(v).lstrip("E")) for v in values if str(v).lstrip("E").isdigit()]


def _logo() -> str:
    data = (_HERE / "assets" / "kirke-seal.svg").read_bytes()
    return "data:image/svg+xml;base64," + base64.b64encode(data).decode("ascii")


def render_report(stored: StoredReport, evidence: dict[int, Filed], public_url: str) -> str:
    """The report page. Printed with the browser's print rules it is exactly three A4 pages."""
    sheet, draft = stored.sheet, stored.written
    lang = sheet.lang
    citations = Citations(evidence, lang)
    env = _ENV.overlay()
    env.filters.update(cite=citations.cite, ref=lambda v: citations.sup(_ids(v)), refs=lambda v: citations.sup(_ids(v)),
                       daymonth=lambda d: i18n.day_month(d, lang))
    window = sheet.charts.get(draft.crowd_charts[0].chart) if draft.crowd_charts else None
    body = env.get_template("report.html.j2").render(
        lang=lang, T=i18n.TEXT[lang], sheet=sheet, draft=draft, number=f"{sheet.number:04d}", title=draft.title,
        date_long=i18n.full_date(sheet.created_at.date(), lang), focus_day=i18n.day_month(sheet.focus_day, lang),
        traces_heading=i18n.t(lang, "traces_heading", day=i18n.day_month(sheet.traces_day, lang, long=True)),
        crowd_source=_crowd_source(stored, lang), method_note=i18n.t(lang, "method_note", n=sheet.n_people),
        url_text=re.sub(r"^https?://", "", public_url), logo=_logo(), sources=_LazySources(citations),
    )
    return body


class _LazySources:
    """The sources block is rendered last on the page, after every mark has taken its number."""

    def __init__(self, citations: Citations) -> None:
        self.citations = citations

    def __iter__(self):
        return iter(self.citations.sources())


def _crowd_source(stored: StoredReport, lang: str) -> str:
    kinds = [slot.chart for slot in stored.written.crowd_charts]
    captions = [stored.sheet.charts[k].caption for k in kinds if k in stored.sheet.charts]
    window = next((c for c in captions if c), "")
    match = re.search(r"(Kaynak|Source): .*$", window)
    return match.group(0) if match else i18n.t(lang, "source_record", population="KZAI")


def render_mail(stored: StoredReport, public_url: str, unsubscribe_url: str, chart_src: str) -> dict[str, str]:
    """The mail summary: subject, HTML and plain text. ``chart_src`` is where the chart image
    is found: ``cid:...`` when sent, a file path for the local preview."""
    sheet, draft = stored.sheet, stored.written
    lang = sheet.lang
    answer = strip_citations(draft.short_answer)
    findings = [f"{f.value} {f.label}" + (f" ({f.note})" if f.note else "") for f in draft.findings]
    html = _ENV.get_template("mail.html.j2").render(
        lang=lang, T=i18n.TEXT[lang], sheet=sheet, draft=draft, answer=answer, findings=findings, number=f"{sheet.number:04d}",
        url=public_url, unsubscribe_url=unsubscribe_url, chart_src=chart_src, logo=_logo(),
        date_long=i18n.full_date(sheet.created_at.date(), lang))
    text = "\n".join([f"Kirke · No. {sheet.number:04d}", "", f"“{sheet.question}”", "", draft.title, "", answer, "",
                      *[f"- {line}" for line in findings], "", public_url, "", i18n.t(lang, "mail_footer"),
                      f"{i18n.t(lang, 'mail_unsubscribe')}: {unsubscribe_url}"])
    return {"subject": i18n.t(lang, "mail_subject", title=draft.title), "html": html, "text": text}


def meta_json(stored: StoredReport, prompt_version: str) -> dict[str, Any]:
    """``meta.json`` beside the report files. No email, no name, no question text."""
    sheet = stored.sheet
    return {"number": sheet.number, "rid": sheet.rid, "lang": sheet.lang, "symbol": sheet.symbol,
            "title": stored.written.title, "question_type": stored.classification.question_type,
            "focus_day": str(sheet.focus_day), "created_at": sheet.created_at.isoformat(),
            "prompt_version": prompt_version,
            "charts": [{"file": f"{c.ref}.png", "kind": c.kind} for c in sheet.charts.values()],
            "files": ["index.html", "report.pdf", "meta.json"]}
