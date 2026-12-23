"""Tomorrow's outlook, counted without folding one answer into another.

The live code reads both "flat" and "unsure" as "unclear" (kzai/app/people/outlook.py).
Here they stay apart. "This horizon is not mine" was never offered, so it cannot be counted.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

ANSWERS = ("up", "down", "flat", "unsure", "missing")
FIRST_ASKED = "2026-11-22"      # the first night the question was in the prompt


def label(answer: str | None) -> str:
    if answer is None:
        return "missing"
    if answer not in ANSWERS[:4]:
        raise ValueError(f"unknown answer {answer!r}")
    return answer


def asked(people: pd.DataFrame) -> pd.DataFrame:
    """People who decided themselves on a night when the question was asked."""
    rows = people[(people.order_source == "decision") & (people.night >= FIRST_ASKED)]
    return rows.assign(answer=rows.outlook_tomorrow.map(label))


def counts(people: pd.DataFrame) -> dict[str, int]:
    found = asked(people).answer.value_counts()
    return {name: int(found.get(name, 0)) for name in ANSWERS}


def entropy(share: np.ndarray) -> float:
    """0 when everyone gives one answer, 1 when the answers are spread evenly."""
    share = np.asarray(share, dtype=float)
    positive = share[share > 0]
    return float(-(positive * np.log(positive)).sum() / np.log(len(share)))


def nightly(people: pd.DataFrame) -> pd.DataFrame:
    """Per night: share of each answer, spread over the four answers, and the largest camp."""
    table = pd.crosstab(asked(people).night, asked(people).answer).reindex(columns=ANSWERS[:4], fill_value=0)
    share = table.div(table.sum(axis=1), axis=0)
    share["entropy"] = [entropy(row) for row in table.div(table.sum(axis=1), axis=0).to_numpy()]
    share["largest_camp"] = share[list(ANSWERS[:4])].max(axis=1)
    return share
