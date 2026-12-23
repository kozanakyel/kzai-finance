import pytest
from exam import data, orders

from tests.conftest import needs_record

OWN = [{"kind": "stop", "pct": -5.0, "sell_pct": 100.0}]


@pytest.mark.parametrize("source,trigger,standing,expected", [
    ("decision", "judgement", OWN, orders.TONIGHT),
    ("reflex", "stop_loss", OWN, orders.OWN_STANDING),
    ("reflex", "stop_loss", [], orders.FILE_RULE),
    ("reflex", "stop_loss", None, orders.FILE_RULE),
    ("reflex", "take_profit", OWN, orders.FILE_RULE),       # their stop does not make the target theirs
    ("reflex", "dip_buy", OWN, orders.FILE_RULE),
    ("schedule", "dca", [], orders.FILE_RULE),
    ("asleep", "none", OWN, orders.NO_ORDER),
])
def test_author(source, trigger, standing, expected):
    assert orders.author(source, trigger, standing) == expected


def test_an_unknown_source_is_not_guessed():
    with pytest.raises(ValueError):
        orders.author("cron", "judgement", None)


@needs_record
def test_the_split_adds_up_to_the_ledger():
    gaps = orders.reconcile(data.person_nights(), data.runs())
    assert gaps.pop("nights") == 45
    assert gaps.pop("wallet_coin_gap") < 1e-9
    assert all(gap <= orders.CENT + 1e-6 for gap in gaps.values()), gaps


@needs_record
def test_every_dollar_has_one_author():
    people = data.person_nights()
    table = orders.split(people)
    assert table.gross.sum() == pytest.approx(people.fill_usd.abs().sum())
    assert orders.NO_ORDER not in table.index
