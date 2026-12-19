"""Kirke Studio's memory: one table (memory_items), an index the model always sees, a search it calls.

Modelled on Claude Code's memory: a short index goes into every turn (like MEMORY.md), the rest is
found by search when needed (like ripgrep over the memory files). Here the store is Postgres, so the
memory is backed up with the rest of Kirke and the owner can list, edit and forget items in the UI.

    remember      keep one item (kind: fact, preference, decision, finding, hypothesis)
    forget        date an item out; the row stays
    search        full-text search (websearch syntax, 'simple' config), newest first among equals
    index_text    pinned items, decisions and preferences first, then the newest; at most ~1.5K tokens
    items         the list for the UI
"""
from __future__ import annotations

from typing import Any, Literal

from sqlalchemy import case, func, select

from app.infra.db.models import MemoryItem
from app.infra.db.session import session
from app.shared.clock import utcnow

Kind = Literal["fact", "preference", "decision", "finding", "hypothesis"]
KINDS: tuple[str, ...] = ("fact", "preference", "decision", "finding", "hypothesis")
MAX_CHARS = 600
INDEX_CHARS = 6000          # about 1.5K tokens


def _row(r: MemoryItem) -> dict[str, Any]:
    return {"id": r.id, "kind": r.kind, "text": r.text, "tags": list(r.tags or []), "evidence": r.evidence,
            "pinned": r.pinned, "conversation_id": r.conversation_id,
            "created_at": r.created_at.isoformat() if r.created_at else None}


async def remember(text: str, kind: str = "fact", *, tags: list[str] | None = None, evidence: str | None = None,
                   pinned: bool = False, conversation_id: int | None = None) -> dict[str, Any]:
    text = " ".join(text.split())
    if not text:
        raise ValueError("the item is empty")
    if kind not in KINDS:
        raise ValueError(f"kind must be one of {', '.join(KINDS)}")
    async with session() as db:
        # The same note kept twice stays one item.
        same = (await db.execute(select(MemoryItem).where(MemoryItem.forgotten_at.is_(None),
                                                          func.lower(MemoryItem.text) == text[:MAX_CHARS].lower()))).scalars().first()
        if same is not None:
            return _row(same)
        row = MemoryItem(kind=kind, text=text[:MAX_CHARS], tags=[t.strip().lower()[:40] for t in (tags or []) if t.strip()][:8],
                         evidence=evidence, pinned=pinned, conversation_id=conversation_id)
        db.add(row)
        await db.flush()
        await db.refresh(row)
        return _row(row)


async def forget(item_id: int) -> bool:
    async with session() as db:
        row = await db.get(MemoryItem, item_id)
        if row is None or row.forgotten_at is not None:
            return False
        row.forgotten_at = utcnow()
        return True


async def update_item(item_id: int, *, text: str | None = None, kind: str | None = None, pinned: bool | None = None,
                      tags: list[str] | None = None) -> dict[str, Any] | None:
    if kind is not None and kind not in KINDS:
        raise ValueError(f"kind must be one of {', '.join(KINDS)}")
    async with session() as db:
        row = await db.get(MemoryItem, item_id)
        if row is None or row.forgotten_at is not None:
            return None
        if text is not None:
            row.text = " ".join(text.split())[:MAX_CHARS]
        if kind is not None:
            row.kind = kind
        if pinned is not None:
            row.pinned = pinned
        if tags is not None:
            row.tags = [t.strip().lower()[:40] for t in tags if t.strip()][:8]
        await db.flush()
        await db.refresh(row)
        return _row(row)


async def search(query: str, *, kind: str | None = None, limit: int = 8) -> list[dict[str, Any]]:
    """Items matching ``query`` (words, "phrases", -not, or), best first; a tag equal to a word also matches."""
    q = func.websearch_to_tsquery("simple", query)
    words = [w.lower() for w in query.replace('"', " ").split() if w and not w.startswith("-")]
    async with session() as db:
        stmt = (select(MemoryItem, func.ts_rank(MemoryItem.tsv, q).label("rank"))
                .where(MemoryItem.forgotten_at.is_(None))
                .where(MemoryItem.tsv.op("@@")(q) | MemoryItem.tags.overlap(words or [""]))
                .order_by(func.ts_rank(MemoryItem.tsv, q).desc(), MemoryItem.id.desc()).limit(limit))
        if kind:
            stmt = stmt.where(MemoryItem.kind == kind)
        rows = (await db.execute(stmt)).all()
    return [_row(r[0]) for r in rows]


async def items(*, kind: str | None = None, limit: int = 200) -> list[dict[str, Any]]:
    async with session() as db:
        stmt = select(MemoryItem).where(MemoryItem.forgotten_at.is_(None)).order_by(MemoryItem.pinned.desc(), MemoryItem.id.desc()).limit(limit)
        if kind:
            stmt = stmt.where(MemoryItem.kind == kind)
        return [_row(r) for r in (await db.scalars(stmt)).all()]


async def index_items() -> list[dict[str, Any]]:
    """What goes into every turn: pinned first, then decisions and preferences, then the newest."""
    priority = case((MemoryItem.pinned.is_(True), 0), (MemoryItem.kind.in_(("decision", "preference")), 1), else_=2)
    async with session() as db:
        rows = (await db.scalars(select(MemoryItem).where(MemoryItem.forgotten_at.is_(None))
                                 .order_by(priority, MemoryItem.id.desc()).limit(80))).all()
    out, used = [], 0
    for r in rows:
        line = len(r.text) + 30
        if used + line > INDEX_CHARS:
            break
        out.append(_row(r))
        used += line
    return out


def index_text(kept: list[dict[str, Any]], total: int | None = None) -> str:
    if not kept:
        return "## Memory\nNothing is kept yet. Use `remember` when the owner states a preference or a decision, or asks you to keep something."
    lines = "\n".join(f"- [M{m['id']}] ({m['kind']}) {m['text']}" + (f"  #{' #'.join(m['tags'])}" if m["tags"] else "") for m in kept)
    more = f"\n({total - len(kept)} more items are kept: find them with `memory_search`.)" if total and total > len(kept) else \
        "\nFind more with `memory_search` when a question touches something discussed before."
    return f"## Memory (the owner's own; use it, but cite nothing from it as market evidence)\n{lines}{more}"


async def count() -> int:
    async with session() as db:
        return int(await db.scalar(select(func.count(MemoryItem.id)).where(MemoryItem.forgotten_at.is_(None))) or 0)

