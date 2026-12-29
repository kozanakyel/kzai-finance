import numpy as np
import pytest

score = pytest.importorskip("exam.score_mixed")
texts = pytest.importorskip("exam.prompts_mixed", reason="the live app's packages are not installed")
mixed = pytest.importorskip("exam.mixed")


def crowd(share, repeats=4, people=12, nights=10, seed=1):
    return (np.random.default_rng(seed).random((people, nights, repeats)) < share).astype(float)


def test_a_coin_and_a_constant_person_are_not_tied_to_the_night_but_a_person_who_turns_on_some_nights_is():
    assert abs(score.tied_to_the_night(crowd(0.3, people=400))["mean"]) < 0.01
    assert score.tied_to_the_night(np.zeros((12, 10, 4)))["mean"] == 0
    some = np.zeros((12, 10, 4)); some[:, [1, 4, 7]] = 1
    r = score.tied_to_the_night(some)
    assert r["seen"] and r["mean"] == pytest.approx(2 * 3 * 7 / 90)


def test_difference_and_missing_answers():
    more, less = np.ones((12, 10, 2)), np.zeros((12, 10, 2))
    more[0, 0, 0] = np.nan
    assert score.difference(more, less)["mean"] == 1 and score.difference(more, less)["seen"]
    assert not score.difference(crowd(0.3), crowd(0.3, seed=2))["seen"]


def test_one_verdict_for_every_outcome():
    names = ["poles", "second_side", "main_side", "tied_to_the_night", "weight"]
    said = [score.verdict({n: n != off for n in names}) for off in names] + [score.verdict(dict.fromkeys(names, True))]
    assert len(set(said)) == 6


def test_the_four_texts_differ_only_in_the_moments_and_hide_the_mix():
    for code, person in texts.people().items():
        full = {mix: texts.moments(code, mix) for mix in texts.MIXES}
        turned = [sum(a != b for a, b in zip(full["careful"], full[mix])) for mix in texts.MIXES]
        assert turned == [0, 3, 7, 10]
        rest = {texts.system_prompt(code, mix).replace("\n".join(f"- {m}" for m in full[mix]), "") for mix in texts.MIXES}
        assert len(rest) == 1
        personal = person["life"] + person["facts"] + person["line"] + " ".join(full["careful"] + full["chasing"])
        assert not any(word in personal for word in ("FOMO", "CAUT", "cautious", "%", "percent"))
        long, short = (sum(len(m.split()) for m in full[mix]) for mix in ("chasing", "careful"))
        assert 0.85 < long / short < 1.15


def test_no_reserved_night_is_asked():
    import json
    from exam import data
    assert not set(json.loads((data.ROOT / "settings" / "pilot_a.json").read_text())["unused_nights"]) & set(mixed.NIGHTS)
