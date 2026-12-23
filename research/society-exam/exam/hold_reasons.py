"""Why a HOLD was a HOLD, in the person's own words. The labels are defined in CODEBOOK.md."""
from __future__ import annotations

import re
from pathlib import Path

import numpy as np
import pandas as pd

REASONS = ("no_loss_sale", "leader", "schedule", "news", "level", "restraint", "no_cash")
LABELS = Path(__file__).resolve().parent.parent / "labels" / "hold_reasons.csv"
BUILD, CHECK = (100, 20261223), (50, 20261224)      # size, seed

_PEOPLE = r"(?:FOMO-\d\d|\b0[36]\b|nobody I follow|the room|the chat)"
JOURNAL_RULES = (
    ("no_loss_sale", r"(?:sell|sold) nothing (?:under|below)|not sell(?:ing)? (?:under|below|at a loss)"),
    ("leader", (_PEOPLE + r"[^.]*(?:no new|nothing|no adds?\b|not adding|cash stays|holding|ticket shut|sitting in cash|added)"
               r"|(?:no|nothing)[^.]*(?:to copy|from (?:FOMO|the room))")),
    ("schedule", (r"\bband\b|\bpolicy\b|the system|the rule (?:is|has|had)|as set\b|as written|my Friday slice|Friday's slice"
                 r"|Monday's (?:slice|purchase|run|budget)|Monday run|Friday slice|Friday money|change request"
                 r"|orders? (?:I set|keep|are still)|orders running|keep running|off-review|looking days|Sunday(?:'s)? check")),
    ("news", (r"\bfil(?:ed|ing)\b|regulatory page|names bitcoin|document|my pages|inflow|\bprint\b|flow print|holder page"
             r"|alarm list|headline|cannot trace|before deciding|text first|explain")),
    ("level", (r"\bline\b|\blevel\b|clean break|break at either|well under|far under|under (?:the )?\d{5}|above (?:the )?\d{5}"
              r"|cannot call this a turn|target")),
)
PLAN_RULES = (
    ("schedule", r"runs? as (?:set|written)|band check|the system buys"),
    ("news", r"unless a filing|if (?:it|a filing|anything) names bitcoin|before I (?:touch|read)|names a second"),
    ("level", r"\bif\b[^.]*(?:clos|clear|break|hold)[^.]*\d{5}|unless[^.]*\d{5}|\d{5}[^.]*closes above|when[^.]*\d{5}"),
)


def own_holds(people: pd.DataFrame) -> pd.DataFrame:
    return people[(people.order_source == "decision") & (people.action == "HOLD")]


def read_by_rules(journal: str, plan: str | None) -> str:
    """First match wins, journal before plan. Nothing matched means plain restraint."""
    texts = ((JOURNAL_RULES, journal), (PLAN_RULES, plan if isinstance(plan, str) else ""))
    for rules, text in texts:
        for reason, pattern in rules:
            if re.search(pattern, text, flags=re.IGNORECASE):
                return reason
    return "restraint"


def samples(people: pd.DataFrame) -> pd.DataFrame:
    """The two random sets, in the order they were read."""
    holds = own_holds(people)
    build = holds.sample(BUILD[0], random_state=BUILD[1])
    check = holds.drop(build.index).sample(CHECK[0], random_state=CHECK[1])
    return pd.concat([build.assign(set="build"), check.assign(set="check")], ignore_index=True)


def labelled(people: pd.DataFrame) -> pd.DataFrame:
    """Both readings side by side, joined on person and night."""
    labels = pd.read_csv(LABELS, parse_dates=["night"])
    rows = labels.merge(own_holds(people), on=["persona_code", "night"], validate="one_to_one")
    if len(rows) != len(labels):
        raise ValueError("a label points to a night that is not an own HOLD")
    return rows.assign(rules=[read_by_rules(j, p) for j, p in zip(rows.journal, rows.plan)])


def kappa(first: pd.Series, second: pd.Series) -> float:
    """Cohen's kappa: agreement beyond what the label frequencies alone would give."""
    table = pd.crosstab(np.asarray(first), np.asarray(second), normalize=True)
    names = sorted(set(table.index) | set(table.columns))
    table = table.reindex(index=names, columns=names, fill_value=0).to_numpy()
    chance = float(table.sum(axis=0) @ table.sum(axis=1))
    return 1.0 if chance == 1 else float((np.trace(table) - chance) / (1 - chance))


def cash_share(holds: pd.DataFrame) -> pd.Series:
    return holds.cash_before / (holds.cash_before + holds.units_before * holds.close)


def summary(people: pd.DataFrame) -> dict:
    rows = labelled(people)
    check = rows[rows.set == "check"]
    holds = own_holds(people)
    everyone = pd.Series([read_by_rules(j, p) for j, p in zip(holds.journal, holds.plan)])
    return {
        "own_holds": len(holds),
        "rules_all_notes": everyone.value_counts().reindex(REASONS, fill_value=0).to_dict(),
        "reader": rows.reader.value_counts().reindex(REASONS, fill_value=0).to_dict(),
        "rules_same_notes": rows.rules.value_counts().reindex(REASONS, fill_value=0).to_dict(),
        "check_agreement": float((check.reader == check.rules).mean()),
        "check_kappa": kappa(check.reader, check.rules),
        "build_kappa": kappa(rows[rows.set == "build"].reader, rows[rows.set == "build"].rules),
        "lowest_cash_share": float(cash_share(holds).min()),
    }
