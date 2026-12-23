import numpy as np
import pandas as pd
import pytest
from exam import data, human

from tests.conftest import needs_record


def test_slope_reads_the_direction():
    frame = pd.DataFrame({"move_pct": [-2., 0, 2, 4]})
    assert human.slope(frame.assign(change_pct=.1 * frame.move_pct + 3)) == pytest.approx(.1)


def test_only_own_decisions_move_the_active_share():
    night = pd.Timestamp("2026-12-01")
    rows = pd.DataFrame({
        "night": night, "move_pct": 1.0, "order_source": ["decision", "decision", "reflex"],
        "action": ["BUY", "SELL", "SELL"], "fill_units": [2.0, 1.0, 50.0], "units_before": [40.0, 10.0, 50.0]})
    assert human.nightly_active_change(rows).change_pct.iloc[0] == pytest.approx(1.0)


def test_interval_is_wider_when_one_person_gives_all_the_hits():
    rows = pd.DataFrame({"persona_code": np.repeat(list("abcdefghij"), 10)})
    spread = pd.Series([i % 10 == 0 for i in range(100)])
    single = rows.persona_code == "a"
    width = lambda flag: np.subtract(*human.share_interval(rows, flag)[::-1])
    assert width(single) > width(spread)


@needs_record
def test_record_shares_add_up():
    result = human.summary(data.person_nights())
    assert sum(a["share"] for a in result["actions"].values()) == pytest.approx(1)
    assert result["slope"]["nights"] == 45
    assert result["slope"]["interval"][0] < result["slope"]["value"] < result["slope"]["interval"][1]
