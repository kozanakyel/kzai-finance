"""The template's length limits, in characters (citation markers not counted).

They are the room each field has on its A4 page. The validator enforces them and the main
agent's instructions print them, so the two can never disagree.
"""
from __future__ import annotations

LIMITS: dict[str, int] = {
    "title": 60,
    "reframed_note": 80,
    "short_answer": 260,
    "findings.value": 9,
    "findings.label": 20,
    "findings.note": 22,
    "price_chart_title": 58,
    "reading_changes_if": 115,
    "crowd_charts.title": 46,
    "traces_note": 75,
    "similar_days_note": 150,
    "news.headline": 62,
    "news.source": 44,
    "falsifiers": 78,
    "claims.text": 200,
}

COUNTS: dict[str, int] = {"findings": 3, "crowd_charts": 2, "news": 3, "falsifiers": 3}
MAX_SOURCES = 22                # the sources block on page 3 has two columns of eleven lines
MAX_FINDING_EVIDENCE = 2        # source marks that fit beside the label of a finding
FIELDS_WITH_CITATIONS = ("short_answer", "traces_note", "similar_days_note")


def limit_for(field: str) -> int | None:
    """``findings[2].label`` -> the limit of ``findings.label``."""
    name = field
    if "[" in field:
        head, _, tail = field.partition("[")
        name = head + tail.partition("]")[2]
    return LIMITS.get(name)


def limits_for_prompt() -> str:
    lines = [f"- {name}: at most {n} characters" for name, n in LIMITS.items()]
    lines += [f"- {name}: exactly {n} items" for name, n in COUNTS.items()]
    lines.append(f"- findings.evidence: at most {MAX_FINDING_EVIDENCE} ids per finding")
    lines.append(f"- at most {MAX_SOURCES} different sources on the whole report; the page itself cites about eight "
                 "(the focus day, the charts, the traces, the similar days, the macro strip), so cite at most "
                 "fourteen others, and reuse the ids you already cited")
    lines.append("- [E..] markers go only in: " + ", ".join(FIELDS_WITH_CITATIONS) + "; they do not count as characters")
    return "\n".join(lines)
