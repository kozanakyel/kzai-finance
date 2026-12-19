"""The research agent's store, kept out of its context the way Claude Code keeps files out of its context.

Claude Code never pastes a whole repository into the model: it greps, then reads the few lines that matter. The
research agent works the same way here:

    save          a page, paper or long API result goes into research_sources; the agent gets back an id, the
                  title and a 300-character head, never the full text
    grep          a regular expression over one source or all of this chat's sources: matching lines with one
                  line either side, at most 30 lines
    search        Postgres full-text search over every source ever read (ts_headline snippets)
    note, recall  the agent's memory (research_notes): what it found for a question, with its source ids;
                  recall searches it and counts each hit
    Meter         per task: what was saved, what reached the agent, what the extractor read, what memory gave

Every member has their own store: each call is for one member (``member_id``, else the member whose turn is
running; app/studio/members.py scope), and nothing one member read or noted is visible to another.
"""
from __future__ import annotations

from app.shared.text import no_nul

import json

import re
from dataclasses import asdict, dataclass, field
from typing import Any

from sqlalchemy import func, select, update

from app.infra.db.models import ResearchNote, ResearchSource
from app.infra.db.session import session
from app.shared.clock import utcnow
from app.studio.members import scope

HEAD_CHARS = 300
GREP_LINES = 30
SNIPPET_WORDS = 30


def _mine(stmt, table, member_id: int | None = None):
    mid = scope(member_id)
    return stmt.where(table.member_id == mid) if mid is not None else stmt


@dataclass
class Meter:
    """What one research task moved, in characters (about four to a token) and calls."""

    sources_saved: int = 0
    chars_saved: int = 0            # full texts kept in SQL
    chars_to_agent: int = 0         # what the store's tools and the extractor returned to the agent
    extractor_calls: int = 0
    extractor_chars_read: int = 0
    extractor_usd: float = 0.0
    greps: int = 0
    searches: int = 0
    recalls: int = 0
    recall_hits: int = 0
    notes_saved: int = 0
    capped_results: int = 0         # tool results too long for the context, saved as a source instead
    source_ids: list[int] = field(default_factory=list)

    def sent(self, out: Any) -> Any:
        self.chars_to_agent += len(str(out))
        return out

    def as_dict(self) -> dict[str, Any]:
        out = asdict(self)
        out["extractor_usd"] = round(self.extractor_usd, 6)
        out["kept_out_of_context_pct"] = round(100 * (1 - self.chars_to_agent / self.chars_saved), 1) if self.chars_saved else None
        return out



def _flat(value: Any) -> bool:
    """A record that reads well on one line: a dict of scalars and short lists of scalars."""
    if not isinstance(value, dict):
        return False
    for v in value.values():
        if isinstance(v, dict):
            return False
        if isinstance(v, list) and (len(v) > 12 or any(isinstance(x, (dict, list)) for x in v)):
            return False
    return True


def records_text(data: Any, path: str = "") -> str:
    """An API answer as greppable text: each record (a dict of scalars) on one line with its path, so a date and
    its value come back together from find_in_source; other values as ``path: value``."""
    lines: list[str] = []

    def walk(value: Any, at: str) -> None:
        if isinstance(value, list):
            for i, item in enumerate(value):
                walk(item, f"{at}[{i}]")
        elif _flat(value):
            lines.append(f"{at} {json.dumps(value, default=str, ensure_ascii=False)}")
        elif isinstance(value, dict):
            for k, v in value.items():
                walk(v, f"{at}.{k}" if at else str(k))
        else:
            lines.append(f"{at}: {value}")

    walk(data, path)
    return "\n".join(lines)


async def save(text: str, *, url: str | None = None, title: str | None = None, kind: str = "web",
               conversation_id: int | None = None, member_id: int | None = None) -> dict[str, Any]:
    text, title, url = no_nul(text), no_nul(title), no_nul(url)
    async with session() as db:
        row = ResearchSource(url=url, title=(title or "")[:300] or None, kind=kind, text=text, chars=len(text),
                             conversation_id=conversation_id, member_id=scope(member_id))
        db.add(row)
        await db.flush()
        return {"id": row.id, "title": row.title, "url": url, "chars": len(text), "head": text[:HEAD_CHARS]}


async def get(source_id: int, *, member_id: int | None = None) -> ResearchSource | None:
    async with session() as db:
        row = await db.get(ResearchSource, source_id)
    mid = scope(member_id)
    return None if row is None or (mid is not None and row.member_id != mid) else row


async def by_url(url: str, *, member_id: int | None = None) -> ResearchSource | None:
    async with session() as db:
        return (await db.execute(_mine(select(ResearchSource).where(ResearchSource.url == url, ResearchSource.kind == "web"),
                                       ResearchSource, member_id)
                                 .order_by(ResearchSource.id.desc()).limit(1))).scalar_one_or_none()


def grep_text(text: str, pattern: str, *, context: int = 1, limit: int = GREP_LINES) -> list[str]:
    """Lines of ``text`` matching ``pattern`` (case-insensitive regex; a plain word works), with ``context`` lines
    either side, numbered, at most ``limit`` lines."""
    try:
        rx = re.compile(pattern, re.IGNORECASE)
    except re.error:
        rx = re.compile(re.escape(pattern), re.IGNORECASE)
    lines = text.splitlines()
    keep: list[int] = []
    for i, line in enumerate(lines):
        if rx.search(line):
            keep.extend(range(max(0, i - context), min(len(lines), i + context + 1)))
    out, seen = [], set()
    for i in keep:
        if i in seen:
            continue
        seen.add(i)
        out.append(f"{i + 1}: {lines[i][:400]}")
        if len(out) >= limit:
            break
    return out


async def grep(pattern: str, *, source_id: int | None = None, conversation_id: int | None = None,
               member_id: int | None = None) -> list[dict[str, Any]]:
    async with session() as db:
        q = _mine(select(ResearchSource), ResearchSource, member_id)
        if source_id is not None:
            q = q.where(ResearchSource.id == source_id)
        elif conversation_id is not None:
            q = q.where(ResearchSource.conversation_id == conversation_id)
        rows = (await db.execute(q.order_by(ResearchSource.id.desc()).limit(40))).scalars().all()
    hits, budget = [], GREP_LINES
    for r in rows:
        lines = grep_text(r.text, pattern, limit=budget)
        if lines:
            hits.append({"source": r.id, "title": r.title, "lines": lines})
            budget -= len(lines)
            if budget <= 0:
                break
    return hits


async def search(query: str, *, limit: int = 6, member_id: int | None = None) -> list[dict[str, Any]]:
    tsq = func.websearch_to_tsquery("simple", query)
    async with session() as db:
        rows = (await db.execute(_mine(
            select(ResearchSource.id, ResearchSource.title, ResearchSource.url, ResearchSource.chars,
                   func.ts_headline("simple", ResearchSource.text, tsq,
                                    f"MaxWords={SNIPPET_WORDS},MinWords=10,MaxFragments=2,FragmentDelimiter= … "))
            .where(ResearchSource.tsv.op("@@")(tsq)), ResearchSource, member_id)
            .order_by(func.ts_rank(ResearchSource.tsv, tsq).desc()).limit(limit))).all()
    return [{"source": r[0], "title": r[1], "url": r[2], "chars": r[3], "snippet": r[4]} for r in rows]


async def note(question: str, text: str, *, source_ids: list[int] | None = None, tags: list[str] | None = None,
               member_id: int | None = None) -> int:
    async with session() as db:
        row = ResearchNote(question=no_nul(question)[:1000], text=no_nul(text)[:4000], source_ids=list(source_ids or []),
                           tags=list(tags or []), member_id=scope(member_id))
        db.add(row)
        await db.flush()
        return row.id


async def recall(query: str, *, limit: int = 5, member_id: int | None = None) -> list[dict[str, Any]]:
    """Notes matching ``query`` (full text), best first; each hit is counted."""
    tsq = func.websearch_to_tsquery("simple", query)
    async with session() as db:
        rows = (await db.execute(_mine(select(ResearchNote).where(ResearchNote.tsv.op("@@")(tsq)), ResearchNote, member_id)
                                 .order_by(func.ts_rank(ResearchNote.tsv, tsq).desc()).limit(limit))).scalars().all()
        if rows:
            await db.execute(update(ResearchNote).where(ResearchNote.id.in_([r.id for r in rows]))
                             .values(recalls=ResearchNote.recalls + 1, last_recalled_at=utcnow()))
        return [{"note": r.id, "question": r.question, "text": r.text, "sources": list(r.source_ids or []),
                 "date": r.created_at.date().isoformat() if r.created_at else None} for r in rows]


async def stats(*, member_id: int | None = None) -> dict[str, Any]:
    """The store as a whole (one member's): what is kept, what memory has given back."""
    async with session() as db:
        src = (await db.execute(_mine(select(func.count(ResearchSource.id), func.coalesce(func.sum(ResearchSource.chars), 0)),
                                      ResearchSource, member_id))).one()
        notes = (await db.execute(_mine(select(func.count(ResearchNote.id), func.coalesce(func.sum(ResearchNote.recalls), 0),
                                               func.count(ResearchNote.id).filter(ResearchNote.recalls > 0)),
                                        ResearchNote, member_id))).one()
    return {"sources": src[0], "source_chars": int(src[1]), "approx_tokens_kept_out": int(src[1]) // 4,
            "notes": notes[0], "recalls": int(notes[1]), "notes_recalled": notes[2]}
