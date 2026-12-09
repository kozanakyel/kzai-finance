"""The task the editor receives: the whole draft, its outline, the charts and the fact pool."""
from __future__ import annotations

import json

from app.agents.desks.pool import pool_text
from app.documents.types import Section, SectionBrief
from app.runtime.state import RunState


def words(sections: list[Section]) -> int:
    return sum(len(p.split()) for s in sections for p in s.paragraphs)


def editor_task(state: RunState, *, tier: str, title: str, dek: str, sections: list[Section],
                outline: list[SectionBrief], length: tuple[int, int]) -> str:
    draft = {"tier": tier, "title": title, "dek": dek, "sections": [s.model_dump(mode="json") for s in sections]}
    return "\n\n".join([
        f"The tier is {tier}; its length is {length[0]} to {length[1]} words; the draft has {words(sections)}.",
        "The outline the sections were written from:\n" + json.dumps([b.model_dump(mode="json") for b in outline], ensure_ascii=False),
        "The draft:\n" + json.dumps(draft, ensure_ascii=False, indent=1),
        "The charts placed in it (check that each title is a claim the fact pool supports and each reading line "
        "matches the chart):\n" + "\n".join(f"- {c.id} ({c.kind}): title \"{c.title}\"; reading \"{c.reading}\""
                                              for c in state.charts.values()),
        "The fact pool (the only figures the draft may print, with their evidence ids):\n" + pool_text(state),
        "Return your EditorNotes."])
