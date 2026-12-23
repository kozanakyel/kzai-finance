import pytest

pilot_a = pytest.importorskip("exam.pilot_a", reason="the live app's packages are not installed")

NIGHTS = [f"2026-12-{day:02d}" for day in range(1, 11)]
PEOPLE = [f"P-{i:02d}" for i in range(38)]
SETTINGS = {"pilot_nights": NIGHTS, "people": PEOPLE}


def rows(story, blank="unsure", skip=()):
    out = []
    for night in NIGHTS:
        for i, code in enumerate(PEOPLE):
            for run in pilot_a.batch.RUNS:
                said = story(i) if run.startswith("story") else blank
                answer = {"outlook": {"tomorrow": said, "chance_up_this_week": 40}, "action": "HOLD"}
                out.append({"id": f"{night}_{code}_{run}", "answer": None if (i, run) in skip else answer,
                            "usage": {"output_tokens": 1000}, "model": "m"})
    return out


def test_people_with_their_own_answers():
    result = pilot_a.summary(rows(lambda i: "down" if i % 2 else "up"), SETTINGS)
    assert result["people_apart"]["mean"] == pytest.approx(19 / 37)
    assert result["answers"]["story1"] == {"down": 190, "unsure": 0, "flat": 0, "up": 190}
    assert result["cost_usd"] == pytest.approx(1520 * 1000 * 0.25e-6)


def test_one_model_in_costumes():
    result = pilot_a.summary(rows(lambda i: "down"), SETTINGS)
    assert (result["story_effect"]["mean"], result["people_apart"]["mean"]) == (1, 0)


def test_too_many_missing_answers_stop_the_judging():
    with pytest.raises(ValueError, match="missing"):
        pilot_a.summary(rows(lambda i: "down", skip={(i, "story1") for i in range(3)}), SETTINGS)


def test_actions_are_counted_per_group():
    after = pytest.importorskip("exam.pilot_a_after")
    np = pytest.importorskip("numpy")
    action = np.array([[["BUY", "BUY", "HOLD", "HOLD"], ["SELL", "HOLD", "HOLD", "HOLD"]]])
    table = after.by_group(action, ["fomo", "panic"])
    assert table["fomo"]["BUY"] == 1 and table["panic"]["SELL"] == .5 and table["no_story"]["HOLD"] == 1
