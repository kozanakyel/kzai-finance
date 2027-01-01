"""The two mails of a finished run: "a draft is ready" to the owner, and the answer to the asker.

Kirke's mail style, as in the intake mails: a bone card under the terracotta band, Georgia for
headings. Mails carry no citation marks; the page has the sources. Nothing is sent here: the mail
tool sends what these return, and a reader gets nothing until the owner says so in his Claude
session.
"""
from __future__ import annotations

import re
from pathlib import Path
from typing import TYPE_CHECKING, Any

from jinja2 import Environment, FileSystemLoader, select_autoescape
from markupsafe import Markup, escape

from app.documents.render import (TIER_NAMES, day_month, find_problems, plain, reading_minutes, uncited, week_of,
                                  words)
from app.documents.types import PRINTED_TIERS, Publication

if TYPE_CHECKING:
    from app.runtime.state import RunState

_ENV = Environment(loader=FileSystemLoader(Path(__file__).parent / "templates"),
                   autoescape=select_autoescape(["html", "j2"]), trim_blocks=True, lstrip_blocks=True)
_BOLD = re.compile(r"\*\*(?=\S)(.+?)(?<=\S)\*\*")
_ITALIC = re.compile(r"(?<![\w*])\*(?=\S)(.+?)(?<=\S)\*(?![\w*])")


def _rich(text: str | None) -> Markup:
    """Mail prose: escaped, emphasis kept, citation marks dropped."""
    out = str(escape(uncited(text)))
    return Markup(_ITALIC.sub(r"<i>\1</i>", _BOLD.sub(r"<b>\1</b>", out)))


def _paragraphs(text: str | None) -> list[str]:
    return [p for p in re.split(r"\n\s*\n", text or "") if p.strip()]


def _usd(value: float) -> str:
    return f"${value:,.2f}"


def owner_draft_mail(state: "RunState", publication: Publication, links: dict[str, Any], *,
                     checks: list[str] | None = None, number: int | None = None) -> dict[str, str]:
    """The owner's mail when a draft is ready: what it is, its links, what it cost, the run's notes
    and the output check (``find_problems`` when ``checks`` is not given), and how to publish or
    send it. ``links`` is what ``store_draft`` returned (``link``, ``pdf_link``)."""
    checks = find_problems(publication, state) if checks is None else checks
    title, tier = plain(publication.title), TIER_NAMES[publication.tier]
    weekly = state.kind == "weekly"
    if weekly:
        kind_line = f"Weekly issue {number} · draft" if number else "Weekly issue · draft"
        subject = f"Kirke: the draft of issue {number} is ready · {title}" if number else f"Kirke: a weekly draft is ready · {title}"
        next_step = (f"Nothing is published until you say so. To publish it{f' as issue {number}' if number else ''}, "
                     f"reply in your Claude session: “publish the weekly draft of run {state.run_id}”. "
                     "To change something first, say what in the same session.")
    else:
        kind_line = f"Answer · {tier} · draft"
        subject = f"Kirke: a draft answer is ready · {title}"
        next_step = (f"Nothing is sent until you say so. To send it to the asker, reply in your Claude session: "
                     f"“send the answer of run {state.run_id}”. To change something first, say what in the same session.")
    texts = [publication.dek, publication.answer, *publication.watch,
             *[p for s in publication.sections for p in [*s.paragraphs, s.pull_quote or ""]]]
    placed = {c for s in publication.sections for c in s.charts}
    cost = state.cost
    facts = [("Kind", f"weekly issue{f' {number}' if number else ''}" if weekly else "answer to a question"),
             ("Tier", tier), ("Window", week_of(state.window_start, state.window_end)), ("Run", f"#{state.run_id}"),
             ("Length", f"{sum(words(t) for t in texts):,} words · {reading_minutes(publication)} min read · "
                        f"{len(publication.sections)} sections · {len(placed)} charts"),
             ("Evidence", f"{len(state.log.rows)} rows filed"),
             ("Cost", f"{_usd(cost.total_usd)} (models {_usd(cost.model_usd)}, data {_usd(cost.total_usd - cost.model_usd)}) "
                      f"of a {_usd(state.cost_cap_usd)} cap")]
    values = {"subject": subject, "day": day_month(state.today), "kind_line": kind_line,
              "question": None if weekly else state.question, "title": title, "dek": plain(publication.dek),
              "link": links.get("link"), "pdf_link": links.get("pdf_link"), "facts": facts, "checks": checks,
              "notes": list(state.notes), "next_step": next_step}
    html = _ENV.get_template("owner_draft.html.j2").render(**values)
    lines = [subject, "", kind_line]
    if values["question"]:
        lines += [f"“{values['question']}”"]
    lines += ["", title, values["dek"], "", f"Draft: {values['link']}"]
    if values["pdf_link"]:
        lines.append(f"PDF: {values['pdf_link']}")
    lines += ["", *[f"{label}: {value}" for label, value in facts], "", "The output check:"]
    lines += [f"- {c}" for c in checks] or ["- nothing to fix"]
    lines += ["", "Notes from the run:", *([f"- {n}" for n in state.notes] or ["- none"]), "", next_step]
    return {"subject": subject, "html": html, "text": "\n".join(lines) + "\n"}


def answer_mail(publication: Publication, link: str, unsubscribe_url: str, *, question: str | None = None,
                pdf_link: str | None = None, subject: str | None = None, note: str | None = None) -> dict[str, str]:
    """The mail to the asker. A short answer is the mail itself, with a link to its sources; a longer
    tier sends its dek, key numbers and a link to the page (and its PDF for a printed tier). ``subject``
    and ``note`` are what the main agent set with prepare_mail."""
    title = plain(publication.title)
    short = publication.tier == "short_answer"
    printed = publication.tier in PRINTED_TIERS
    if subject:
        subject = plain(subject)
    elif short:
        subject = f"Your answer from Kirke: {title}"
    elif printed:
        subject = f"Your report is ready: {title}"
    else:
        subject = f"Your answer is ready: {title}"
    note = plain(note) if note else None
    pdf_link = pdf_link or (f"{link.rstrip('/')}/report.pdf" if printed else None)
    key_numbers = [{"value": plain(k.value), "label": plain(k.label), "note": plain(k.note) if k.note else None}
                   for k in publication.key_numbers]
    minutes = reading_minutes(publication)
    html = _ENV.get_template("answer.html.j2").render(
        subject=subject, tag="answer" if not printed else "report", question=question,
        reframed=plain(publication.reframed_note) if publication.reframed_note else None, title=title, short=short,
        answer=[_rich(p) for p in _paragraphs(publication.answer)], dek=_rich(publication.dek), key_numbers=key_numbers,
        link=link, pdf_link=pdf_link, minutes=minutes, cta="Read the full report" if printed else "Read the full answer",
        stop_url=unsubscribe_url, note=note)
    lines = [f"Kirke · {'report' if printed else 'answer'}", ""]
    if note:
        lines += [note, ""]
    if question:
        lines += [f"Your question: “{question}”", ""]
    if publication.reframed_note:
        lines += [plain(publication.reframed_note), ""]
    lines += [title, ""]
    if short:
        for paragraph in _paragraphs(publication.answer):
            lines += [plain(paragraph), ""]
        lines.append(f"The sources of every figure: {link}")
    else:
        for paragraph in [publication.dek, *_paragraphs(publication.answer)]:
            lines += [plain(paragraph), ""] if plain(paragraph) else []
        lines += [f"- {k['value']} {k['label']}" + (f" ({k['note']})" if k["note"] else "") for k in key_numbers]
        lines += ["", f"{'Read the full report' if printed else 'Read the full answer'} ({minutes} min): {link}"]
        if pdf_link:
            lines.append(f"The PDF: {pdf_link}")
    lines += ["", "Simulated research: it describes the record of KZAI's simulated crowd and real market data. "
                  "It is not investment advice.", f"Stop these mails: {unsubscribe_url}"]
    return {"subject": subject, "html": html, "text": "\n".join(lines) + "\n"}


def letter_mail(publication: Publication, link: str, picture: str, *, number: int | None = None,
                hero_title: str = "") -> dict[str, str]:
    """The weekly letter as a mail: the title, the main picture, the first claim and a link to the rest.
    ``picture`` is the address of the main picture's PNG (or ``cid:...`` when it is attached)."""
    title, first = plain(publication.title), publication.sections[0]
    html = _ENV.get_template("letter_mail.html.j2").render(
        title=title, dek=_rich(publication.dek), picture=picture, alt=plain(hero_title) or title, heading=plain(first.title),
        paragraphs=[_rich(p) for p in first.paragraphs[:2]], quote=_rich(first.pull_quote) if first.pull_quote else None,
        quote_by=first.pull_quote_by, link=link, minutes=reading_minutes(publication),
        issue=f"Kirke Weekly · Issue {number}" if number else "Kirke Weekly")
    lines = [title, "", plain(publication.dek), "", plain(first.title), *[plain(p) for p in first.paragraphs[:2]], "",
             f"Read the letter ({reading_minutes(publication)} min): {link}", "",
             "Simulated research, not investment advice."]
    return {"subject": title, "html": html, "text": "\n".join(lines) + "\n"}
