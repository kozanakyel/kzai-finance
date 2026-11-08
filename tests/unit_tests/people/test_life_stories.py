"""Every written life on disk passes the reviewer's first check — free tier, pure files."""
from __future__ import annotations

import re

import pytest
import yaml

from app.crowd.population import load_home
from app.people.homes import list_codes, list_populations, read_story_files
from app.people.life import StoryDraft, check_story

pytestmark = pytest.mark.free

WRITTEN = [
    (pop, code)
    for pop in list_populations()
    for code in list_codes(pop)
    if read_story_files(pop, code) is not None
]
CODE = re.compile(r"\b[A-Z]{4,5}-\d{2}\b")


def _draft(pop: str, code: str) -> StoryDraft:
    files = read_story_files(pop, code)
    return StoryDraft(life=yaml.safe_load(files["life.yaml"]), story=files["story.md"], summary=files["summary.md"])


def _known(pop: str, code: str) -> set[str]:
    """Whom a person can name: friends, whom they follow, who follows them, and their group mates."""
    social = {c: load_home(pop, c).spec.social for c in list_codes(pop)}
    mine = social[code]
    known = (set(mine.friends) | set(mine.follows)) if mine else set()
    for other, s in social.items():
        if s is None or other == code:
            continue
        if code in s.follows or code in s.friends:
            known.add(other)
        if mine and set(mine.groups) & set(s.groups):
            known.add(other)
    return known


def test_some_lives_are_written():
    assert WRITTEN, "no person on disk has life.yaml, story.md and summary.md yet"


@pytest.mark.parametrize(("pop", "code"), WRITTEN)
def test_a_written_life_is_ready_for_a_reader(pop, code):
    home = load_home(pop, code)
    social = home.spec.social
    problems = check_story(
        _draft(pop, code),
        code,
        home.spec.backstory,
        friends=dict(social.friends) if social else {},
        population_codes=set(list_codes(pop)),
    )
    assert problems == []


@pytest.mark.parametrize(("pop", "code"), WRITTEN)
def test_a_life_names_only_people_it_has_a_tie_to(pop, code):
    files = read_story_files(pop, code)
    named = set(CODE.findall(files["story.md"] + files["summary.md"]))
    known = _known(pop, code)
    assert named <= known | {code}, f"names people it has no tie to: {sorted(named - known - {code})}"


def test_the_checker_catches_the_obvious():
    life = {
        "age": 40, "gender": "woman", "place": "x", "timezone": "UTC", "job": "x", "education": "x", "household": "x",
        "crypto_history": [{"year": 2021, "event": "x", "outcome": "x"}],
        "media_diet": [{"source": "x", "kind": "feed", "how_often": "x"}],
        "social_role": "regular",
        "day_plan": [{"start": "08:00", "end": "09:00", "what": "x"}, {"start": "10:00", "end": "11:00", "what": "y"}],
        "memories": [{"year": 2000, "text": "a", "salience": 1}] * 3,
    }
    draft = StoryDraft(life=life, story="short story about ZZZZ-01", summary="I am ABCD-01.")
    problems = check_story(draft, "ABCD-01", "22, student", friends={"FOMO-01": "friend"}, population_codes={"ABCD-01"})
    text = " ".join(problems)
    assert "story has" in text and "summary has" in text
    assert "age 40 contradicts" in text
    assert "ZZZZ-01" in text and "FOMO-01" in text and "its own code" in text
