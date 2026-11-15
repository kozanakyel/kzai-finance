"""Steps 10 and 11: render the stored report, file it under the person's folder, and (only when
someone runs ``send``) mail the summary.

Files follow the R2 layout: ``u/{code}/{yymmdd}-{rid}/index.html, report.pdf, c1..cN.png,
meta.json``. The mail summary is also written to ``storage/mail/`` as a preview that nobody
is sent; sending is a separate, explicit command and needs an approved report.
"""
from __future__ import annotations

import asyncio
import base64
import json
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from desk.charts import catalogue
from desk.config.settings import settings
from desk.evidence.log import EvidenceLog
from desk.infra.db.models import Report, Request, Subscriber
from desk.infra.db.session import session
from desk.infra.mail.resend import ResendService
from desk.infra.storage.base import ReportStorage, public_url, report_prefix, report_storage
from desk.infra.storage.local import LocalStorage
from desk.infra.tracing import traceable
from desk.pipeline.state import ReportRun
from desk.report.pdf import print_pdf
from desk.report.render import meta_json, render_mail, render_report
from desk.report.sheet import StoredReport
from desk.shared.errors import QueueRuleError


@dataclass
class Delivered:
    prefix: str
    html_key: str
    pdf_key: str
    html_path: str
    pdf_path: str
    mail_preview_path: str
    public_url: str


def unsubscribe_url(token: str) -> str:
    return f"{settings.public_base_url.rstrip('/')}/unsubscribe?token={token}"


@traceable(run_type="chain", name="render", process_inputs=lambda i: {"report": i["stored"].sheet.number})
async def render_and_store(stored: StoredReport, log: EvidenceLog, *, prompt_version: str, unsub_token: str,
                           chart_pngs: dict[str, bytes], storage: ReportStorage | None = None) -> Delivered:
    """Write every file of a report. ``chart_pngs`` maps a chart kind to its PNG."""
    storage = storage or report_storage()
    sheet = stored.sheet
    day = sheet.created_at.date()
    prefix = report_prefix(sheet.code, day, sheet.rid)
    link = public_url(settings.public_base_url, sheet.code, day, sheet.rid)
    html = render_report(stored, log.rows, link)
    pdf = await print_pdf(html)
    files = {f"{prefix}/index.html": (html.encode("utf-8"), "text/html; charset=utf-8"),
             f"{prefix}/report.pdf": (pdf, "application/pdf"),
             f"{prefix}/meta.json": (json.dumps(meta_json(stored, prompt_version), ensure_ascii=False, indent=2).encode("utf-8"),
                                     "application/json")}
    for kind, chart in sheet.charts.items():
        if kind in chart_pngs:
            files[f"{prefix}/{chart.ref}.png"] = (chart_pngs[kind], "image/png")
    await asyncio.gather(*[storage.put(key, data, content_type) for key, (data, content_type) in files.items()])

    # The mail summary as a preview file, only where files are local. Its chart points at the stored PNG.
    preview_path = ""
    if isinstance(storage, LocalStorage):
        first_chart = f"{prefix}/{sheet.charts['price_verdicts'].ref}.png"
        preview = settings.storage_dir / "mail" / f"{day:%y%m%d}-{sheet.rid}.html"
        mail = render_mail(stored, link, unsubscribe_url(unsub_token), Path(storage.location(first_chart)).as_uri())
        preview.parent.mkdir(parents=True, exist_ok=True)
        preview.write_text(mail["html"], encoding="utf-8")
        preview_path = str(preview)
    return Delivered(prefix=prefix, html_key=f"{prefix}/index.html", pdf_key=f"{prefix}/report.pdf",
                     html_path=storage.location(f"{prefix}/index.html"), pdf_path=storage.location(f"{prefix}/report.pdf"),
                     mail_preview_path=preview_path, public_url=link)


def chart_pngs(run: ReportRun) -> dict[str, bytes]:
    return {kind: image.png for kind, (image, _) in run.charts.items()}


async def redraw_pngs(stored: StoredReport, log: EvidenceLog, days: list[dict]) -> dict[str, bytes]:
    """The mail PNGs of a stored report, drawn again from the rows each chart's evidence holds."""
    def draw() -> dict[str, bytes]:
        pngs = {}
        for kind, chart in stored.sheet.charts.items():
            filed = log.get(chart.evidence)
            if filed is None:
                continue
            rows = filed.data.get("days") or []
            first, last = date.fromisoformat(rows[0]["date"]), date.fromisoformat(rows[-1]["date"])
            window = [d for d in days if d["run"]["simulation_date"] <= str(last)]
            image, _ = catalogue.render(kind, window, start=date.fromisoformat(filed.data.get("start") or str(first)),
                                        end=date.fromisoformat(filed.data.get("end") or str(last)),
                                        lang=stored.sheet.lang, side=filed.data.get("side"))
            pngs[kind] = image.png
        return pngs

    return await asyncio.to_thread(draw)


async def send_report(report_id: int, storage: ReportStorage | None = None) -> str:
    """Mail the summary of an approved report with the PDF attached. Returns Resend's message id.
    Nothing in the desk calls this by itself; it runs only from the ``send`` command."""
    storage = storage or report_storage()
    async with session() as db:
        report = await db.get(Report, report_id)
        if report is None:
            raise QueueRuleError(f"there is no report {report_id}")
        if report.status != "approved":
            raise QueueRuleError(f"report {report_id} is {report.status}; only an approved report is sent")
        request = await db.get(Request, report.request_id)
        subscriber = await db.get(Subscriber, request.subscriber_id)
        stored = StoredReport.model_validate(report.draft)
        pdf_key, to, token = report.pdf_path, subscriber.email, subscriber.unsub_token
    sheet = stored.sheet
    day = sheet.created_at.date()
    prefix = report_prefix(sheet.code, day, sheet.rid)
    link = public_url(settings.public_base_url, sheet.code, day, sheet.rid)
    mail = render_mail(stored, link, unsubscribe_url(token), "cid:chart1")
    pdf, png = await asyncio.gather(storage.get(pdf_key), storage.get(f"{prefix}/{sheet.charts['price_verdicts'].ref}.png"))
    message_id = await ResendService().send(
        to=[to], subject=mail["subject"], html=mail["html"], text=mail["text"], from_=settings.mail_from,
        tags={"kind": "report", "report": str(sheet.number)},
        attachments=[{"filename": f"kirke-{sheet.number:04d}.pdf", "content": base64.b64encode(pdf).decode("ascii")},
                     {"filename": "chart.png", "content": base64.b64encode(png).decode("ascii"), "content_id": "chart1"}])
    async with session() as db:
        report = await db.get(Report, report_id)
        report.status = "sent"
    return message_id
