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

ACK = {"subject": "We have your question", "lead": "We have your question.", "when": "You will hear from us within two days.",
       "how": "Kirke does not write a separate report for every question: some get a short mail, some are answered in the weekly letter.",
       "what": "Kirke writes research on Bitcoin from the record of KZAI's simulated crowd. It gives no investment advice.",
       "why": "You are getting this because you left a question on kirkeai.org.", "stop": "Stop these mails", "asked": "YOUR QUESTION"}
KIND = {"state": "state", "event": "event", "news": "news", "mirror": "mirror", "record": "record", "none": "none"}
MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")


def unsubscribe_url(token: str) -> str:
    return f"{settings.public_base_url.rstrip('/')}/unsubscribe?token={token}"


def acknowledgement(question: str, unsub_token: str) -> dict[str, str]:
    stop = unsubscribe_url(unsub_token)
    html = _ENV.get_template("ack.html.j2").render(T=ACK, question=question, stop_url=stop)
    text = f"{ACK['lead']}\n\n\"{question}\"\n\n{ACK['when']} {ACK['how']}\n\n{ACK['what']}\n\n{ACK['why']}\n{ACK['stop']}: {stop}\n"
    return {"subject": ACK["subject"], "html": html, "text": text}


def guard_line(guard: dict[str, Any]) -> dict[str, Any]:
    """The guard's reading as the owner reads it."""
    if not guard.get("ok"):
        return {"read": False, "parts": [], "unsure": []}
    p = guard.get("probability") or {}

    def pct(name: str) -> str:
        return f" ({round(p[name] * 100)}%)" if name in p else ""

    parts = [("in scope" if guard.get("in_scope") == "yes" else "out of scope") + pct("in_scope"),
             "kind: " + KIND.get(guard.get("kind"), str(guard.get("kind"))) + pct("kind"),
             ("a short answer would do" if guard.get("answer_size") == "short_mail" else "needs a report") + pct("answer_size")]
    if guard.get("asks_for_advice") == "yes":
        parts.append("asks for advice")
    if guard.get("asks_for_forecast") == "yes":
        parts.append("asks for a price forecast")
    names = {"in_scope": "scope", "kind": "kind", "answer_size": "answer size", "asks_for_advice": "advice", "asks_for_forecast": "forecast"}
    return {"read": True, "parts": parts, "unsure": [names.get(n, n) for n in guard.get("unsure") or []]}


def digest(questions: list[dict[str, Any]], now: datetime) -> dict[str, str]:
    day = f"{now.day} {MONTHS[now.month - 1]}"
    rows = []
    for q in questions:
        at = q.get("received_at")
        rows.append({**q, "when": f"{at.day} {MONTHS[at.month - 1]} {at:%H:%M} UTC" if at else "", "reading": guard_line(q.get("guard") or {})})
    n = len(rows)
    subject = f"Kirke: {n} new question{'s' if n != 1 else ''} ({day})"
    html = _ENV.get_template("digest.html.j2").render(rows=rows, day=day, n=n)
    lines = [f"Kirke: {n} new question{'s' if n != 1 else ''}, {day}", ""]
    for r in rows:
        reading = ", ".join(r["reading"]["parts"]) if r["reading"]["read"] else "the guard has not read it yet"
        unsure = f" | unsure: {', '.join(r['reading']['unsure'])}" if r["reading"]["unsure"] else ""
        lines += [f"#{r['id']} · {r['when']} · {r['email']} · {r['lang']}", f"  {r['question']}", f"  Jev: {reading}{unsure}", ""]
    lines.append("No answer was sent. Askers only got the \"we have your question, within two days\" mail.")
    return {"subject": subject, "html": html, "text": "\n".join(lines)}
