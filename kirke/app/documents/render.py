"""The page of a publication: one HTML file from the Publication, the run's evidence and its charts.

Three layouts by tier: the weekly issue (masthead with the issue number and the week), the report
(medium and long) and the short page (short answer, short analysis). Headings, kickers and their
order come from the Publication; this module only sets them on the page, in issue 1's look.

Every ``[E12]`` in the text becomes a small numbered mark linking into the sources list, numbered in
order of first use and coloured by where the row came from: sea blue for KZAI's simulated crowd,
terracotta for the market data Kirke gathered. A section's charts are inlined as SVG between its
paragraphs, as issue 1 placed them. The same page prints to A4 (its print rules) for the PDF.

``find_problems`` is the output check: what in a publication the page cannot stand behind.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date
from functools import lru_cache
from pathlib import Path
from typing import TYPE_CHECKING, Any, Iterable

from jinja2 import Environment, FileSystemLoader, select_autoescape
from markupsafe import Markup, escape

from app.charts.kinds import CHART_KINDS
from app.documents.citations import cited_url_problems, reader_link
from app.documents.types import Publication, Section
from app.evidence.log import Filed

if TYPE_CHECKING:
    from app.runtime.state import RunState

_HERE = Path(__file__).parent
_ENV = Environment(loader=FileSystemLoader(_HERE / "templates"), autoescape=select_autoescape(["html", "j2"]),
                   trim_blocks=True, lstrip_blocks=True)

# A group of citations as writers type them: [E12], [E12, E13]; a run is groups side by side.
_GROUP = re.compile(r"\[E\d+(?:\s*[,;]\s*E\d+)*\]")
_RUN = re.compile(r"\s*\[E\d+(?:\s*[,;]\s*E\d+)*\](?:\s*\[E\d+(?:\s*[,;]\s*E\d+)*\])*")
_ID = re.compile(r"E(\d+)")
_BOLD = re.compile(r"\*\*(?=\S)(.+?)(?<=\S)\*\*")
_ITALIC = re.compile(r"(?<![\w*])\*(?=\S)(.+?)(?<=\S)\*(?![\w*])")

LAYOUTS = {"weekly_issue": "weekly", "medium_report": "report", "long_report": "report",
           "short_answer": "short", "short_analysis": "short"}
TIER_NAMES = {"weekly_issue": "weekly issue", "medium_report": "report", "long_report": "long report",
              "short_answer": "short answer", "short_analysis": "short analysis"}
_TAGS = {"weekly": "weekly", "report": "report", "short": "answer"}
_CROWD_KINDS = ("kzai.", "crowd.", "days.", "views.", "temperaments.")
MONTHS = ("January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
          "November", "December")
TITLE_MAX = 90
SECTION_TITLE_MAX = 80
SHORT_ANSWER_WORDS = 150


def day_month(day: date, long: bool = False) -> str:
    """'14 Nov', or '14 November'."""
    month = MONTHS[day.month - 1]
    return f"{day.day} {month if long else month[:3]}"


def full_date(day: date) -> str:
    """'15 November 2026'."""
    return f"{day_month(day, long=True)} {day.year}"


def week_of(start: date, end: date) -> str:
    """'8–14 November 2026'; '29 November – 5 December 2026'; '28 December 2026 – 3 January 2027'."""
    if start.year != end.year:
        return f"{full_date(start)} – {full_date(end)}"
    if start.month != end.month:
        return f"{day_month(start, long=True)} – {full_date(end)}"
    return full_date(end) if start.day == end.day else f"{start.day}–{full_date(end)}"


def cited(text: str | None) -> list[str]:
    """Evidence ids a text cites, in order, each once: ``['E12', 'E13']``."""
    ids = [f"E{n}" for group in _GROUP.findall(text or "") for n in _ID.findall(group)]
    return list(dict.fromkeys(ids))


def side_of(row: Filed) -> str:
    """``crowd`` for a row of KZAI's simulated crowd, ``market`` for anything Kirke gathered elsewhere."""
    kind = row.kind or ""
    if kind.startswith("chart.") and kind[len("chart."):] in CHART_KINDS:
        return "crowd" if CHART_KINDS[kind[len("chart."):]][0] == "crowd" else "market"
    if kind.startswith(_CROWD_KINDS) or row.source.upper().startswith("KZAI"):
        return "crowd"
    return "market"


def uncited(text: str | None) -> str:
    """Text without its citations, in every form the page reads them."""
    return " ".join(_RUN.sub("", text or "").split())


def plain(text: str | None) -> str:
    """Text without citations or emphasis marks: for headings, mails and the index of issues."""
    return _ITALIC.sub(r"\1", _BOLD.sub(r"\1", uncited(text))).strip()


def words(text: str | None) -> int:
    return len(plain(text).split())


def reading_minutes(publication: Publication) -> int:
    """Minutes to read the piece at 200 words a minute; at least one."""
    texts = [publication.dek, *publication.summary, publication.market_scene, publication.answer, *publication.watch,
             publication.last_check, *[p for s in publication.sections for p in [*s.paragraphs, s.pull_quote or ""]]]
    return max(1, round(sum(words(t) for t in texts) / 200))


def _link(url: str | None) -> str | None:
    """A source address a reader can open: public http(s) only, never an API or internal host."""
    return reader_link(url)


def _css_string(text: str) -> str:
    """A CSS string literal, safe inside a <style> element."""
    text = " ".join(text.split()).replace("\\", "\\\\").replace('"', '\\"').replace("<", "\\3c ")
    return f'"{text}"'


def _key(value: Any) -> str:
    text = str(value).strip().strip("[]").strip().upper()
    return f"E{text}" if text.isdigit() else text


@dataclass
class Marks:
    """Numbers the cited evidence rows in the order the page first shows them."""

    rows: dict[int, Filed]
    order: list[int] = field(default_factory=list)

    def number(self, key: str) -> int | None:
        row_id = int(key[1:]) if key[:1] == "E" and key[1:].isdigit() else -1
        if row_id not in self.rows:
            return None
        if row_id not in self.order:
            self.order.append(row_id)
        return self.order.index(row_id) + 1

    def sup(self, keys: str | Iterable[str]) -> Markup:
        """Small numbered marks for evidence ids; ids not in the log are left out."""
        if isinstance(keys, str):
            keys = [keys]
        marks = []
        for key in dict.fromkeys(_key(k) for k in keys):
            n = self.number(key)
            if n is not None:
                marks.append(f'<a href="#src{n}" class="{side_of(self.rows[int(key[1:])])}">{n}</a>')
        return Markup(f'<sup class="src">{"".join(marks)}</sup>') if marks else Markup("")

    def text(self, raw: str | None) -> Markup:
        """Prose with light marks and citations -> escaped HTML with emphasis and numbered marks."""
        out = str(escape(" ".join((raw or "").split())))
        out = _ITALIC.sub(r"<em>\1</em>", _BOLD.sub(r"<strong>\1</strong>", out))

        def group(match: re.Match) -> str:
            mark = str(self.sup(f"E{n}" for n in _ID.findall(match.group(0))))
            follows = out[match.end():match.end() + 1]
            return mark + (" " if mark and follows.isalnum() else "")

        return Markup(_RUN.sub(group, out))

    def sources(self) -> list[dict[str, Any]]:
        """The cited rows in mark order: number, source, link, when it was retrieved, colour."""
        listed = []
        for n, row_id in enumerate(self.order, 1):
            row = self.rows[row_id]
            listed.append({"n": n, "source": row.source, "url": _link(row.url), "side": side_of(row),
                           "retrieved_at": row.cite()["retrieved_at"]})
        return listed

    def grouped(self) -> list[dict[str, Any]]:
        """The same rows, one line per source: a letter cites the crowd's record many times."""
        groups: dict[tuple[str, str | None], dict[str, Any]] = {}
        for s in self.sources():
            group = groups.setdefault((s["source"], s["url"]), {**s, "marks": []})
            group["marks"].append(s["n"])
        return list(groups.values())


def _split(text: str | None) -> list[str]:
    return [p.strip() for p in re.split(r"\n\s*\n", text or "") if p.strip()]


def _record(days: list[dict[str, Any]]) -> dict[str, Any] | None:
    """What the KZAI days behind a page cover: first and last day, how many, how many live."""
    runs = [d.get("run") or {} for d in days or []]
    dates = sorted(date.fromisoformat(str(r["simulation_date"])[:10]) for r in runs if r.get("simulation_date"))
    if not dates:
        return None
    modes = [(r.get("mode") or "").lower() for r in runs]
    people = next((r.get("n_personas") for r in reversed(runs) if r.get("n_personas")), None)
    return {"first": dates[0], "last": dates[-1], "n": len(dates), "live": modes.count("live"),
            "replay": modes.count("replay"), "people": people}


@lru_cache(maxsize=1)
def _assets() -> tuple[str, str]:
    seal = (_HERE / "assets" / "kirke-seal.svg").read_text(encoding="utf-8")
    seal = seal[seal.index("<svg"):].replace('role="img"', 'aria-hidden="true"', 1)
    css = "".join((_HERE / "assets" / name).read_text(encoding="utf-8") for name in ("page.css", "letter.css"))
    return css, seal


def _side(rows: Iterable[Filed]) -> str:
    sides = {side_of(r) for r in rows}
    return sides.pop() if len(sides) == 1 else "both"


def _blocks(section: Section, state: "RunState") -> list[dict[str, Any]]:
    """A section's paragraphs with its charts between them: chart i after paragraph i, the rest
    after the last paragraph. A chart that was not drawn is left out (``find_problems`` names it)."""
    charts = []
    for chart_id in section.charts:
        ref, svg = state.charts.get(chart_id), state.chart_svgs.get(chart_id)
        if ref is None or not svg:
            continue
        rows = [row for key in (ref.evidence, *ref.also) if (row := state.log.get(key)) is not None]
        source = "; ".join(dict.fromkeys(re.sub(r",\s*charted by Kirke$", "", row.source) for row in rows)) or "this run's data, charted by Kirke"
        charts.append({"chart": ref, "svg": svg, "source": source})
    paragraphs = [p for p in section.paragraphs if p.strip()]
    after: dict[int, list[dict[str, Any]]] = {}
    for i, chart in enumerate(charts):
        after.setdefault(min(i, max(len(paragraphs) - 1, 0)), []).append(chart)
    blocks: list[dict[str, Any]] = []
    for i, paragraph in enumerate(paragraphs):
        blocks += [{"text": paragraph}, *after.get(i, [])]
    return blocks if paragraphs else charts


def _hero(publication: Publication, state: "RunState") -> dict[str, Any] | None:
    """A letter's main picture, as a block of its own."""
    if not publication.hero:
        return None
    lone = Section(id="hero", title="", paragraphs=[""], charts=[publication.hero])
    return next(iter(_blocks(lone, state)), None)


def _about(record: dict[str, Any] | None, layout: str) -> tuple[str, str]:
    """The note on the crowd for the method block, and the record line for the foot."""
    people = f"{record['people']} " if record and record.get("people") else ""
    note = (f"KZAI's crowd is a simulation: {people}artificial Bitcoin investors, each with a written life, a simulated "
            "wallet and one of six temperaments. They are not real people and their money is not real.")
    if not record:
        return note, "KZAI's crowd is a simulation"
    first, last = record["first"], record["last"]
    since = day_month(first, long=True) + (f" {first.year}" if first.year != last.year else "")
    note += (f" The KZAI days behind this {'issue' if layout == 'weekly' else 'page'} run from {since} to "
             f"{full_date(last)}: {record['n']} days, {record['live']} of them live (simulated at that day's close) "
             f"and {record['replay']} replays (written after the fact).")
    foot = f"KZAI record: {day_month(first)} – {day_month(last)} {last.year}, {record['n']} days, {record['live']} of them live"
    return note, foot


def render_page(publication: Publication, state: "RunState", *, number: int | None = None,
                pdf_url: str | None = None) -> str:
    """The page of a publication, as one self-contained HTML file (styles, seal and charts inline).

    ``number`` is the issue number a weekly is printed with ("Issue n" in its masthead);
    ``pdf_url`` is where the page's PDF will be, for the link beside the page (printed tiers)."""
    css, seal = _assets()
    marks = Marks(state.log.rows)
    env = _ENV.overlay()
    env.filters.update(cite=marks.text, refs=marks.sup, day_month=lambda day: day_month(date.fromisoformat(day)))
    layout = LAYOUTS[publication.tier]
    title = plain(publication.title)
    today = full_date(state.today)
    week = week_of(state.window_start, state.window_end)
    minutes = reading_minutes(publication)

    if layout == "weekly":
        name = f"Kirke Weekly Issue {number}" if number else "Kirke Weekly"
        heads = {"doc_title": name, "meta_top": f"Issue {number} · {today}" if number else f"Kirke Weekly · {today}",
                 "meta_bottom": f"{week} · {minutes} min read" if publication.shape else f"Bitcoin · {week} · {minutes} min read",
                 "running": f"Kirke Weekly · Issue {number} · {week}" if number else f"Kirke Weekly · {week}",
                 "description": f"{name} · {week} · {title}. The record of KZAI's simulated crowd beside real market "
                                "data. Not investment advice."}
    else:
        tier = TIER_NAMES[publication.tier]
        heads = {"doc_title": f"Kirke · {title}", "meta_top": f"{tier.capitalize()} · {today}",
                 "meta_bottom": f"Bitcoin · {minutes} min read" if layout == "report" else "Bitcoin",
                 "running": f"Kirke · {tier} · {today}",
                 "description": f"{title}. Kirke's research on Bitcoin and KZAI's simulated crowd. Not investment advice."}

    key_numbers = [{"value": plain(k.value), "label": plain(k.label), "note": plain(k.note) if k.note else None,
                    "evidence": k.evidence, "side": _side(r for r in map(state.log.get, k.evidence) if r is not None)}
                   for k in publication.key_numbers]
    sections = [{"kicker": plain(s.kicker) if s.kicker else None, "title": plain(s.title), "side": s.side, "box": s.box,
                 "pull_quote": s.pull_quote, "pull_quote_by": s.pull_quote_by, "blocks": _blocks(s, state)} for s in publication.sections]
    about_crowd, foot_record = _about(_record(state.days), layout)

    from app.documents.weekly_market import market_panel
    template = "letter.html.j2" if publication.shape else "page.html.j2"
    return env.get_template(template).render(
        panel=market_panel(state.days, state.window_start, state.window_end, publication.events) if publication.market_scene else [],
        hero=_hero(publication, state), shape=publication.shape,
        pub=publication, layout=layout, title=title, number=number if layout == "weekly" else None, pdf_url=pdf_url,
        doc_title=heads["doc_title"], description=heads["description"], meta_top=heads["meta_top"],
        meta_bottom=heads["meta_bottom"], running_title=Markup(_css_string(heads["running"])),
        css=Markup(css), seal=Markup(seal), tag=_TAGS[layout], eyebrow=f"This week · {week}",
        question=state.question if layout != "weekly" else None, answer=_split(publication.answer),
        key_numbers=key_numbers, columns=len(key_numbers) if len(key_numbers) <= 4 else 3,
        sections=sections, sources=marks.sources, grouped_sources=marks.grouped,
        watch_label="What to watch next week" if layout == "weekly" else "What would change this reading",
        about_kirke=("Kirke is a behavioural finance research publication. It studies real on-chain, ETF, derivatives "
                     "and macro data beside the daily record of KZAI's simulated investors; every figure carries the "
                     "number of its source."),
        about_crowd=about_crowd,
        method_note=("How this was made: the data, the arithmetic and the charts come from code, from the sources "
                     "listed above at the times shown; the text was written by Kirke's agents from those data."),
        foot_record=foot_record,
    )


def find_problems(publication: Publication, state: "RunState") -> list[str]:
    """What the page cannot stand behind, one sentence each; empty when the publication is clean.

    Citations not in this run's evidence, charts not drawn in this run, key numbers without
    evidence, empty sections or paragraphs, sections that cite nothing, titles over their length,
    a short answer over 150 words, and a cited source whose address a reader cannot open
    (an internal Docker host, a private IP, the key-gated KZAI API, the MCP endpoint)."""
    log = state.log
    problems: list[str] = []

    def unknown(where: str, text: str | None) -> None:
        for key in cited(text):
            if not log.has(key):
                problems.append(f"{where} cites {key}, which is not in this run's evidence")

    if not plain(publication.title):
        problems.append("the title is empty")
    elif len(publication.title) > TITLE_MAX:
        problems.append(f"the title is {len(publication.title)} characters; keep it to {TITLE_MAX}")
    if not plain(publication.dek):
        problems.append("the dek is empty")
    unknown("the dek", publication.dek)
    unknown("the market scene", publication.market_scene)
    for i, line in enumerate(publication.summary, 1):
        unknown(f"summary line {i}", line)
    for i, event in enumerate(publication.events, 1):
        unknown(f"event {i}", f"[{event.evidence.strip('[]')}]")
    unknown("the answer", publication.answer)
    unknown("the reframed note", publication.reframed_note)
    for i, item in enumerate(publication.watch, 1):
        unknown(f"watch item {i}", item)

    for k in publication.key_numbers:
        known = [e for e in k.evidence if log.has(e)]
        missing = [e for e in k.evidence if not log.has(e)]
        if not known:
            problems.append(f"the key number {k.value} ({k.label}) has no evidence in this run"
                            + (f": {', '.join(missing)} is not in the log" if missing else ""))
        elif missing:
            problems.append(f"the key number {k.value} ({k.label}) cites {', '.join(missing)}, "
                            "which is not in this run's evidence")

    if publication.tier in ("weekly_issue", "medium_report", "long_report") and not publication.sections:
        problems.append(f"a {TIER_NAMES[publication.tier]} needs sections; this one has none")
    for s in publication.sections:
        where = f"section {s.id}"
        if not plain(s.title):
            problems.append(f"{where} has no title")
        elif len(s.title) > SECTION_TITLE_MAX:
            problems.append(f"{where}'s title is {len(s.title)} characters; keep it to {SECTION_TITLE_MAX}")
        if not s.paragraphs:
            problems.append(f"{where} has no paragraphs")
        for i, paragraph in enumerate(s.paragraphs, 1):
            if not plain(paragraph):
                problems.append(f"{where}, paragraph {i} is empty")
        if s.paragraphs and not any(cited(p) for p in s.paragraphs):
            problems.append(f"{where} cites nothing: every figure needs the evidence it rests on, as [E..]")
        for text in [*s.paragraphs, s.pull_quote]:
            unknown(where, text)
        for chart_id in s.charts:
            if chart_id not in state.charts:
                problems.append(f"{where} places chart {chart_id}, which was not drawn in this run")
            elif not state.chart_svgs.get(chart_id):
                problems.append(f"{where} places chart {chart_id}, but its drawing is missing")

    if publication.hero and not state.chart_svgs.get(publication.hero):
        problems.append(f"the main picture {publication.hero} was not drawn in this run")

    cited_keys = set(cited(publication.dek) + cited(publication.market_scene) + cited(publication.answer) + cited(publication.reframed_note))
    cited_keys.update(key for item in [*publication.watch, publication.last_check or ""] for key in cited(item))
    cited_keys.update(e for k in publication.key_numbers for e in k.evidence)
    cited_keys.update([*(key for line in publication.summary for key in cited(line)), *(e.evidence.strip("[]") for e in publication.events)])
    shown = [*([publication.hero] if publication.hero else []), *(cid for s in publication.sections for cid in s.charts)]
    cited_keys.update(e for cid in shown if (c := state.charts.get(cid)) is not None for e in (c.evidence, *c.also))
    for s in publication.sections:
        cited_keys.update(key for text in [*s.paragraphs, s.pull_quote] for key in cited(text))
    for key in cited_keys:
        row = log.get(key)
        if row is not None:
            problems.extend(cited_url_problems(row.url, where=f"source {row.key} ({row.source})"))

    if publication.tier == "short_answer":
        if not plain(publication.answer):
            problems.append("a short answer needs its answer")
        elif words(publication.answer) > SHORT_ANSWER_WORDS:
            problems.append(f"the short answer is {words(publication.answer)} words; keep it to {SHORT_ANSWER_WORDS}")
    return list(dict.fromkeys(problems))
