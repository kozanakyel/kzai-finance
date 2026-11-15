"""The two mails of the question flow: the acknowledgement to the asker and the daily list to the owner.

Neither answers a question. The acknowledgement says the question arrived and when to expect
word; the list tells the owner what came in, with the guard's reading beside each question.
"""
from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any

from jinja2 import Environment, FileSystemLoader, select_autoescape

from desk.config.settings import settings

_ENV = Environment(loader=FileSystemLoader(Path(__file__).parent / "templates"), autoescape=select_autoescape(["html", "j2"]),
                   trim_blocks=True, lstrip_blocks=True)

ACK = {
    "tr": {"subject": "Sorunu aldık", "lead": "Sorunu aldık.", "when": "İki gün içinde sana dönüyoruz.",
           "how": "Kirke her soruya ayrı bir rapor yazmıyor: bazılarını kısa bir postayla, bazılarını haftalık raporda cevaplıyoruz.",
           "what": "Kirke, KZAI'nin simüle kalabalığının kaydından Bitcoin üzerine araştırma yazar. Yatırım tavsiyesi vermez.",
           "why": "Bu postayı kirkeai.org'da soru bıraktığın için aldın.", "stop": "Bir daha posta alma", "asked": "SORDUĞUN SORU"},
    "en": {"subject": "We have your question", "lead": "We have your question.", "when": "You will hear from us within two days.",
           "how": "Kirke does not write a separate report for every question: some get a short mail, some are answered in the weekly letter.",
           "what": "Kirke writes research on Bitcoin from the record of KZAI's simulated crowd. It gives no investment advice.",
           "why": "You are getting this because you left a question on kirkeai.org.", "stop": "Stop these mails", "asked": "YOUR QUESTION"},
}
KIND_TR = {"state": "durum", "event": "olay", "news": "haber", "mirror": "ayna", "record": "karne", "none": "yok"}
MONTHS_TR = ("Oca", "Şub", "Mar", "Nis", "May", "Haz", "Tem", "Ağu", "Eyl", "Eki", "Kas", "Ara")


def unsubscribe_url(token: str) -> str:
    return f"{settings.public_base_url.rstrip('/')}/unsubscribe?token={token}"


def acknowledgement(question: str, lang: str, unsub_token: str) -> dict[str, str]:
    t = ACK.get(lang, ACK["en"])
    stop = unsubscribe_url(unsub_token)
    html = _ENV.get_template("ack.html.j2").render(T=t, question=question, lang=lang, stop_url=stop)
    text = f"{t['lead']}\n\n\"{question}\"\n\n{t['when']} {t['how']}\n\n{t['what']}\n\n{t['why']}\n{t['stop']}: {stop}\n"
    return {"subject": t["subject"], "html": html, "text": text}


def guard_line(guard: dict[str, Any]) -> dict[str, Any]:
    """The guard's reading as the owner reads it, in Turkish."""
    if not guard.get("ok"):
        return {"read": False, "parts": [], "unsure": []}
    p = guard.get("probability") or {}

    def pct(name: str) -> str:
        return f" (%{round(p[name] * 100)})" if name in p else ""

    parts = [("kapsamda" if guard.get("in_scope") == "yes" else "kapsam dışı") + pct("in_scope"),
             "tür: " + KIND_TR.get(guard.get("kind"), str(guard.get("kind"))) + pct("kind"),
             ("kısa cevap yeter" if guard.get("answer_size") == "short_mail" else "rapor ister") + pct("answer_size")]
    if guard.get("asks_for_advice") == "yes":
        parts.append("tavsiye istiyor")
    if guard.get("asks_for_forecast") == "yes":
        parts.append("fiyat tahmini istiyor")
    names = {"in_scope": "kapsam", "kind": "tür", "answer_size": "cevap boyu", "asks_for_advice": "tavsiye", "asks_for_forecast": "tahmin"}
    return {"read": True, "parts": parts, "unsure": [names.get(n, n) for n in guard.get("unsure") or []]}


def digest(questions: list[dict[str, Any]], now: datetime) -> dict[str, str]:
    day = f"{now.day} {MONTHS_TR[now.month - 1]}"
    rows = []
    for q in questions:
        at = q.get("received_at")
        rows.append({**q, "when": f"{at.day} {MONTHS_TR[at.month - 1]} {at:%H:%M} UTC" if at else "", "reading": guard_line(q.get("guard") or {})})
    subject = f"Kirke: {len(rows)} yeni soru ({day})"
    html = _ENV.get_template("digest.html.j2").render(rows=rows, day=day, n=len(rows))
    lines = [f"Kirke: {len(rows)} yeni soru, {day}", ""]
    for r in rows:
        reading = ", ".join(r["reading"]["parts"]) if r["reading"]["read"] else "kapı okuyamadı"
        unsure = f" | emin değil: {', '.join(r['reading']['unsure'])}" if r["reading"]["unsure"] else ""
        lines += [f"#{r['id']} · {r['when']} · {r['email']} · {r['lang']}", f"  {r['question']}", f"  Jev: {reading}{unsure}", ""]
    lines.append("Hiçbirine cevap gitmedi. Soranlara yalnızca \"sorunu aldık, iki gün içinde dönüyoruz\" postası gitti.")
    return {"subject": subject, "html": html, "text": "\n".join(lines)}
