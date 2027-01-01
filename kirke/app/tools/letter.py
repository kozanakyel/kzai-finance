"""The weekly letter's tools: ask the record, draw the finding, find a paper, have the finding attacked.

    query_record    one SELECT over the run's record (app/crowd/record.py); its rows become evidence
    draw_picture    a Vega-Lite chart over filed rows; the agent gets the phone drawing back to look at
    draw_flow       ribbons from sources to targets, for who moved whom
    find_papers     new papers by topic (free)
    read_paper      one paper read in full by the extractor; its quoted passages become evidence
    challenge       the sceptic: a second agent that tries to explain the finding away
"""
from __future__ import annotations

import asyncio
import json
import re
from datetime import timedelta
from typing import Any

from pydantic_ai import BinaryContent, ToolReturn

from app.charts import picture
from app.crowd.record import CROWD_TABLES, MARKET_TABLES
from app.documents.types import ChartRef
from app.evidence.figures import unheld
from app.evidence.log import Datum
from app.infra.tracing import trace
from app.kzai.public import kzai_public_url
from app.kzai.temperaments import has_persona_code
from app.sources import papers, scrape
from app.tools.base import Ctx, failure, filed

SHOWN_ROWS = 60            # rows an agent sees of a query; the evidence and the pictures hold all of them
MAX_PICTURES = 12          # drawings of one letter, redrawn ones included
PAPER_CHARS = 200_000


def _query_datum(state: Any, sql: str, question: str) -> Datum:
    from app.crowd.loading import MARKET_SOURCE

    tables: set[str] = set()
    columns, rows, cut = state.record.query(sql, tables=tables)
    crowd = bool(tables.intersection(CROWD_TABLES))
    market = bool(tables.intersection(MARKET_TABLES))
    data = {"question": question, "sql": sql, "columns": columns, "n_rows": len(rows), "rows": rows}
    if cut:
        data["cut"] = f"only the first {len(rows)} rows; aggregate in SQL"
    if "press" in tables:
        labels = ["Google News Bitcoin headlines"]
        if crowd:
            labels.append("KZAI's simulation")
        if market:
            labels.append(MARKET_SOURCE[0])
        url = rows[0].get("url") if len(rows) == 1 else None
        return Datum(" and ".join(labels), url if isinstance(url, str) and url.startswith("https://news.google.com/") else None,
                     data, kind="news.record")
    if market and not crowd:
        return Datum(MARKET_SOURCE[0], MARKET_SOURCE[1], data, kind="market.record")
    label = "KZAI's stored days, counted by Kirke" if not market else "KZAI's stored days beside Binance's prices, counted by Kirke"
    return Datum(label, kzai_public_url("record"), data, kind="kzai.record")


async def query_record(ctx: Ctx, question: str, sql: str) -> dict[str, Any]:
    """Ask the record one question in SQLite's SQL and file the answer as evidence. Do the arithmetic here
    (shares, sums, differences, rankings), because the letter may print only figures that are in filed rows.

    Args:
        question: what you want to know, in plain words.
        sql: one SELECT, or WITH ... SELECT, over the tables in your task. At most 400 rows come back; you see the
            first 60. Give every computed column a short name with AS.
    """
    if ctx.deps.record is None:
        return failure("query_record", "this run has no record")
    try:
        datum = await asyncio.to_thread(_query_datum, ctx.deps, sql, question)
    except ValueError as exc:
        return failure("query_record", str(exc))
    row = await ctx.deps.log.add(datum)
    data = datum.data
    out = {"ok": True, "evidence": row.key, "columns": data["columns"], "n_rows": data["n_rows"],
           "rows": [list(r.values()) for r in data["rows"][:SHOWN_ROWS]]}
    if data["n_rows"] > SHOWN_ROWS:
        out["note"] = f"{SHOWN_ROWS} of {data['n_rows']} rows shown; a picture drawn on {row.key} uses all of them"
    return out


def _table(ctx: Ctx, evidence: str) -> list[dict[str, Any]] | None:
    row = ctx.deps.log.get(evidence)
    rows = row.data.get("rows") if row and isinstance(row.data, dict) else None
    return rows if rows and isinstance(rows[0], dict) else None


def _own_ids(svg: str, prefix: str) -> str:
    """Several drawings share a page: each keeps its ids to itself."""
    svg = re.sub(r'\bid="([^"]+)"', rf'id="{prefix}\1"', svg)
    svg = re.sub(r"url\(#([^)]+)\)", rf"url(#{prefix}\1)", svg)
    return re.sub(r'href="#([^"]+)"', rf'href="#{prefix}\1"', svg)


async def _keep(ctx: Ctx, drawn: picture.Picture, *, title: str, reading: str, evidence: str, also: list[str] | None = None) -> Any:
    state = ctx.deps
    svg = "".join(_own_ids(part, f"p{len(state.charts) + 1}{tag}-") for part, tag in
                  ((drawn.narrow, "n"), (drawn.wide, "w"), (drawn.paper, "p")))
    if has_persona_code(re.sub(r"<[^>]+>", " ", svg)):
        return failure("picture", "a person's code is printed in the picture; give people a label in SQL, such as 'Trader 1'")
    cid = await state.next_chart_id()
    svg_key, png_key = f"{state.prefix}/charts/{cid}.svg", f"{state.prefix}/charts/{cid}.png"
    await asyncio.gather(state.store.put(svg_key, drawn.wide.encode("utf-8"), "image/svg+xml"),
                         state.store.put(png_key, drawn.png_mail, "image/png"))
    state.charts[cid] = ChartRef(id=cid, kind="picture", title=title, reading=reading, evidence=evidence, also=also or [],
                                 svg_key=svg_key, png_key=png_key)
    state.chart_svgs[cid] = svg
    return ToolReturn(return_value={"ok": True, "picture": cid, "evidence": evidence},
                      content=[f"Picture {cid} as a phone shows it. Look once: is the finding visible in two seconds, is every label "
                               "readable, is anything cut off or overlapping? Redraw only for a real fault.",
                               BinaryContent(data=drawn.png_narrow, media_type="image/png")])


def _refused(ctx: Ctx, title: str) -> str | None:
    if len(title) > 80:
        return f"the title is {len(title)} characters; keep it to 80"
    if len(ctx.deps.charts) >= MAX_PICTURES:
        return f"{MAX_PICTURES} pictures are drawn; use the ones you have"
    return None


async def draw_picture(ctx: Ctx, title: str, reading: str, evidence: list[str], spec: dict[str, Any]) -> Any:
    """Draw a chart you design as a Vega-Lite spec over filed rows, and get the phone version back to look at.

    Args:
        title: the claim the picture shows, at most 80 characters. The page prints it; do not repeat it in the spec.
        reading: one line on how to read it, with the days it covers.
        evidence: the evidence ids whose rows it draws. The first is the default data; name another inside a layer or
            a concat with "data": {"name": "E14"}. Numbers never go into the spec.
        spec: the Vega-Lite spec without data values, width, config or colours of your own. Colours are the names
            $crowd (KZAI's crowd, or buying), $market (the real market, or selling), $ink, $dim, $mute and $line.
    """
    if (why := _refused(ctx, title)) is not None:
        return failure("draw_picture", why)
    tables = {key: _table(ctx, key) for key in evidence}
    missing = [k for k, rows in tables.items() if rows is None]
    if missing or not tables:
        return failure("draw_picture", f"{', '.join(missing) or 'no evidence'}: give ids returned by query_record with at least one row")
    loose = unheld(f"{title} {reading}", tables.values())
    if loose:
        return failure("draw_picture", f"caption figures absent from the plotted rows: {', '.join(loose)}")
    problems = picture.spec_problems(spec, tables)
    if problems:
        return failure("draw_picture", "; ".join(problems[:6]))
    async with trace("picture", run_type="tool", inputs={"title": title, "evidence": evidence, "spec": spec}) as span:
        try:
            drawn = await asyncio.to_thread(picture.draw, spec, tables)
        except ValueError as exc:
            span.set(outputs={"ok": False, "error": str(exc)})
            return failure("draw_picture", str(exc))
        return await _keep(ctx, drawn, title=title, reading=reading, evidence=evidence[0], also=list(tables)[1:])


async def draw_flow(ctx: Ctx, title: str, reading: str, evidence: str, left_label: str, right_label: str) -> Any:
    """Draw ribbons from sources to targets, each as thick as its dollars: who moved whom, or where money went.

    Args:
        title: the claim the picture shows, at most 80 characters.
        reading: one line on how to read it, with the days it covers.
        evidence: rows with the columns source, target and value (positive dollars), and optionally source_own: what
            the source itself traded, printed beside its name. At most 6 sources, 8 targets, 24 ribbons.
        left_label, right_label: what the two sides are, a few words each.
    """
    if (why := _refused(ctx, title)) is not None:
        return failure("draw_flow", why)
    rows = _table(ctx, evidence)
    if rows is None:
        return failure("draw_flow", f"{evidence}: give an id returned by query_record with at least one row")
    loose = unheld(f"{title} {reading} {left_label} {right_label}", [rows])
    if loose:
        return failure("draw_flow", f"caption figures absent from the plotted rows: {', '.join(loose)}")
    try:
        drawn = await asyncio.to_thread(picture.draw_flow, rows, left_label, right_label)
    except ValueError as exc:
        return failure("draw_flow", str(exc))
    return await _keep(ctx, drawn, title=title, reading=reading, evidence=evidence)


async def find_papers(ctx: Ctx, query: str, months: int = 6) -> dict[str, Any]:
    """Papers on a topic published in the last ``months`` months before the week's end, from arXiv and OpenAlex (journals,
    NBER, SSRN, central banks), with abstracts. Free. An abstract is for choosing; cite a paper only after read_paper.

    Args:
        query: three to six words on the mechanism, e.g. "herding retail investors cryptocurrency".
        months: how far back, 1 to 36 (default 6).
    """
    end = ctx.deps.window_end
    since = end - timedelta(days=30 * max(1, min(int(months), 36)))
    return await filed(ctx, "Papers", lambda: papers.search(query, since, end))


async def read_paper(ctx: Ctx, url: str, citation: str, question: str) -> dict[str, Any]:
    """Read one paper's text and get back only the passages, quoted, that answer your question; they become evidence.

    Args:
        url: the paper's address, its PDF when you have one (an arXiv abstract link is read as the full paper).
        citation: authors, year, title and venue, as the sources list will print it.
        question: what you need from it, e.g. "what did they measure and what did they find about following whales".
    """
    from app.studio.web import extract, full_text_url

    try:
        page = await scrape.read_page(full_text_url(url), max_chars=PAPER_CHARS)
        text = str(page.data.get("text") or "")
        found = await extract(ctx, 0, text, question)
    except Exception as exc:  # noqa: BLE001 - the letter goes on without the paper
        return failure("read_paper", f"{type(exc).__name__}: {exc}")
    if not found["relevant"]:
        return failure("read_paper", f"the paper does not answer that: {found['gist']}")
    row = await ctx.deps.log.add(Datum(citation[:240], url, {**found, "chars_read": len(text)}, kind="papers.read"))
    return row.for_agent()


async def challenge(ctx: Ctx, finding: str, mechanism: str, evidence: list[str]) -> dict[str, Any]:
    """Have the sceptic attack your finding before you write: it queries the same record, looks for the dull
    explanation, and says what wording is fair. Required before you return the letter. At most three times.

    Args:
        finding: the finding in one sentence, with its figures.
        mechanism: the behavioural mechanism you think it shows.
        evidence: the evidence ids it rests on.
    """
    from app.agents.letter.sceptic import attack

    state = ctx.deps
    if len(state.challenges) >= 3:
        return failure("challenge", "three findings were challenged; write the strongest one that held, or the week on one page")
    try:
        state.check_budget()
        result = await attack(state, finding, mechanism, evidence)
    except Exception as exc:  # noqa: BLE001
        return failure("challenge", f"{type(exc).__name__}: {exc}")
    state.challenges.append({"finding": finding, **result})
    return {"ok": True, **result}


def evidence_text(state: Any, ids: list[str], limit: int = 40) -> str:
    """Filed rows as another agent reads them."""
    lines = []
    for key in ids:
        row = state.log.get(key)
        if row is None:
            continue
        data = row.data if isinstance(row.data, dict) else {"value": row.data}
        if "rows" in data:
            data = {"question": data.get("question"), "sql": data.get("sql"), "rows": data["rows"][:limit]}
        lines.append(f"[{row.key}] {row.source}\n{json.dumps(data, ensure_ascii=False, default=str)[:6000]}")
    return "\n\n".join(lines)
