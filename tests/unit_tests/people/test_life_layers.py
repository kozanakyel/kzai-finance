"""A written life enters the prompt as two layers; an unwritten one changes nothing — free tier."""
from __future__ import annotations

import pytest

from app.crowd.population import JudgementStack, load_home
from app.people.life import LifeFacts, prompt_memories
from app.people.models import Persona
from app.people.stack import assemble_system_prompt

pytestmark = pytest.mark.free


def _persona(pop: str, code: str) -> Persona:
    home = load_home(pop, code)
    return Persona(population_id=pop, persona_code=code, archetype=home.spec.archetype,
                   model_provider="anthropic", model="claude-haiku-5-5", initial_cash_usd=1.0,
                   home_path=home.home_path, subtype=home.spec.subtype)


def test_a_written_life_loads_its_summary_and_strongest_memories():
    home = load_home("crowd-v3", "FOMO-03")
    assert home.life_summary.startswith("I am twenty-two")
    assert len(home.memories) == 3
    assert all(m[:4].isdigit() for m in home.memories)


def test_an_unwritten_life_loads_nothing():
    home = load_home("crowd-v2", "FOMO-03")
    assert home.life_summary == "" and home.memories == []


def test_the_life_sits_before_the_card_and_the_memories_after_it():
    stack = JudgementStack("crowd-v3")
    prompt = stack.system_prompt(_persona("crowd-v3", "FOMO-03"))
    life, card, memories, voice = (prompt.index(h) for h in ("# My life", "# My card", "# What stays with me", "# My voice"))
    assert life < card < memories < voice


def test_crowd_v2_prompts_are_exactly_the_six_layers_they_were():
    stack = JudgementStack("crowd-v2")
    persona = _persona("crowd-v2", "FOMO-03")
    home = stack.homes["FOMO-03"]
    from app.crowd.population import load_archetype_base, load_subtype

    before = assemble_system_prompt(
        stack.common, load_archetype_base(persona.archetype), load_subtype(persona.archetype, home.spec.subtype),
        home.card, None, home.voice, stack.tasks["decide"],
    )
    assert stack.system_prompt(persona) == before
    assert "# My life" not in before and "# What stays with me" not in before


def test_memories_rank_by_strength_then_recency():
    life = LifeFacts.model_validate({
        "age": 30, "gender": "x", "place": "x", "timezone": "UTC", "job": "x", "education": "x", "household": "x",
        "crypto_history": [{"year": 2021, "event": "x", "outcome": "x"}],
        "media_diet": [{"source": "x", "kind": "feed", "how_often": "x"}], "social_role": "regular",
        "day_plan": [{"start": "08:00", "end": "09:00", "what": "x"}, {"start": "10:00", "end": "11:00", "what": "y"}],
        "memories": [{"year": 2010, "text": "old strong", "salience": 5}, {"year": 2022, "text": "new strong", "salience": 5},
                     {"year": 2024, "text": "weak", "salience": 2}, {"year": 2015, "text": "middle", "salience": 4}],
    })
    assert prompt_memories(life) == ["2022: new strong", "2010: old strong", "2015: middle"]
