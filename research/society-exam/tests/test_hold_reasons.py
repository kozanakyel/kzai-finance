import pandas as pd
import pytest
from exam import data, hold_reasons

from tests.conftest import needs_record


@pytest.mark.parametrize("journal, plan, reason", [
    ("I sell nothing under 86512.98.", None, "no_loss_sale"),
    ("FOMO-03 has no new line to copy.", None, "leader"),
    ("The weight sits inside the band, so nothing was due.", None, "schedule"),
    ("Nothing filed names bitcoin, so I placed no order.", None, "news"),
    ("The price is still under the 61271 line.", None, "level"),
    ("I kept my thumb off the button.", "If it closes above 61271 I buy.", "level"),
    ("I put the phone face down.", None, "restraint"),
])
def test_one_example_per_reason(journal, plan, reason):
    assert hold_reasons.read_by_rules(journal, plan) == reason


def test_kappa_ends():
    same = pd.Series(list("aabb"))
    assert hold_reasons.kappa(same, same) == 1
    assert hold_reasons.kappa(same, pd.Series(list("abab"))) == pytest.approx(0)


@needs_record
def test_labels_are_the_drawn_samples():
    people = data.person_nights()
    drawn = hold_reasons.samples(people)
    labels = pd.read_csv(hold_reasons.LABELS, parse_dates=["night"])
    assert len(hold_reasons.labelled(people)) == 150
    assert (drawn[["set", "persona_code"]].to_numpy() == labels[["set", "persona_code"]].to_numpy()).all()
    assert (drawn.night.to_numpy() == labels.night.to_numpy()).all()
    assert set(labels.reader) <= set(hold_reasons.REASONS)
