import pytest
from exam import costs

PRICES = {"normal": 0.004, "batch": 0.002, "people_per_live_night": 34}


def test_total_is_the_sum_and_batch_is_cheaper():
    normal, batch = costs.steps(PRICES, "normal"), costs.steps(PRICES, "batch")
    assert normal["total"] == pytest.approx(sum(v for k, v in normal.items() if k != "total"))
    assert normal["pilot_a"] == pytest.approx(0.004 * 38 * 40)
    assert batch["total"] < normal["total"]
