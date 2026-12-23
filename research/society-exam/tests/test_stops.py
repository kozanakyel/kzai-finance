import pandas as pd
from exam import data, stops

from tests.conftest import needs_record

NIGHT = pd.Timestamp("2026-12-01")


def person(code, disarmed):
    return {"persona_code": code, "night": NIGHT, "order_source": "decision", "action": "HOLD",
            "state_before": {"disarmed_reflexes": disarmed}, "units_before": 1.0, "close": 100.0}


def prompt(result, experience=()):
    return {"my_standing_orders": {"stop": {"at_pnl_pct": -5.0}}, "my_experience": list(experience),
            "wallet": {"unrealized_pnl_pct": result, "units": 1.0}, "me": {}}


def test_shown_and_true_state_are_kept_apart():
    people = pd.DataFrame([person("A", ["stop_loss"]), person("B", []), person("C", ["stop_loss"])])
    prompts = {("A", "2026-12-01"): prompt(-20.0, ["stop_loss fired"]), ("B", "2026-12-01"): prompt(-1.0)}
    result = stops.summary(people, prompts)
    assert result["decisions_with_prompt"] == 2          # C has no stored prompt
    assert result["holders_shown_a_stop"] == 2
    assert result["of_these_silent"] == result["silent_and_past_level"] == 1
    assert result["all_45_nights"] == {"decisions": 2, "people": 2}


@needs_record
def test_silent_stops_are_exactly_the_ones_past_their_level():
    result = stops.summary(data.person_nights(), data.shown_prompts())
    assert result["of_these_silent"] == result["silent_and_past_level"]
    assert result["armed_but_past_level"] == 0
