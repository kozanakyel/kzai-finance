import pytest
from exam import answers, data

from tests.conftest import needs_record


def test_unsure_is_not_flat_and_nothing_is_not_unsure():
    assert [answers.label(a) for a in ("flat", "unsure", None)] == ["flat", "unsure", "missing"]
    with pytest.raises(ValueError):
        answers.label("sideways")


def test_entropy_ends():
    assert answers.entropy([1, 0, 0, 0]) == 0
    assert answers.entropy([.25] * 4) == pytest.approx(1)
    assert answers.entropy([.5, .5, 0, 0]) == pytest.approx(.5)


@needs_record
def test_every_asked_person_is_counted_once():
    people = data.person_nights()
    assert sum(answers.counts(people).values()) == len(answers.asked(people))
    assert (answers.nightly(people)[list(answers.ANSWERS[:4])].sum(axis=1).round(9) == 1).all()
