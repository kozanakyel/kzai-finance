"""A written life enters the prompt as two layers; an unwritten one changes nothing — free tier."""
from __future__ import annotations

import re

import pytest

from app.crowd.population import JudgementStack, load_home, load_population_homes
from app.people.homes import PERSONAS_ROOT
from app.people.life import LifeFacts, prompt_memories
from app.people.models import Persona
from app.people.stack import assemble_system_prompt

pytestmark = pytest.mark.free


def _persona(pop: str, code: str) -> Persona:
    home = load_home(pop, code)
    return Persona(population_id=pop, persona_code=code, archetype=home.spec.archetype,
                   model_provider="anthropic", model="claude-haiku-5-5", initial_cash_usd=1.0,
                   home_path=home.home_path, subtype=home.spec.subtype)


def test_a_written_life_loads_the_whole_story_every_fact_and_every_memory():
    home = load_home("crowd-v3", "FOMO-03")
    story = (PERSONAS_ROOT / "crowd-v3" / "FOMO-03" / "story.md").read_text(encoding="utf-8").strip()
    assert home.life_story == story
    assert "My crypto history:" in home.life_facts and "My day:" in home.life_facts
    years = [int(m[:4]) for m in home.memories]
    assert len(home.memories) >= 3 and years == sorted(years)


def test_an_unwritten_life_loads_nothing():
    home = load_home("crowd-v2", "FOMO-03")
    assert home.life_story == "" and home.life_facts == "" and home.memories == []


def test_a_written_life_replaces_the_type_scripts_and_the_card():
    stack = JudgementStack("crowd-v3")
    prompt = stack.system_prompt(_persona("crowd-v3", "FOMO-03"))
    life, facts, memories, voice = (prompt.index(h) for h in
                                    ("# My life", "# The facts of my life", "# What stays with me", "# My voice"))
    assert life < facts < memories < voice
    for gone in ("# Archetype", "# Sub-type", "How I read a day", "# My card"):
        assert gone not in prompt, gone


def test_a_written_life_is_not_told_its_type_or_thresholds():
    from app.crowd.inputs import LIFE_HIDDEN_ME_KEYS, build_judgement_payload
    from app.finance.models import WalletState

    persona = _persona("crowd-v3", "FOMO-03").model_copy(update={"traits": {"loss_tolerance_pct": 8.4, "patience_days": 1}})
    state = WalletState(cash_usd=100.0, units=0.0, equity_usd=100.0)
    told = build_judgement_payload(persona, state, {}, {}, None)["me"]
    hidden = build_judgement_payload(persona, state, {}, {}, None, life_written=True)["me"]
    assert set(LIFE_HIDDEN_ME_KEYS) <= set(told)
    assert not set(LIFE_HIDDEN_ME_KEYS) & set(hidden)
    assert hidden["code"] == "FOMO-03"


TRADES_ON_CREDIT = re.compile(r"\b(I|he|she|they) (now )?(use|uses|trade|trades) [^.;]*(leverage|margin|boost|borrow)", re.I)


def test_nobody_in_the_live_crowd_trades_on_credit_today():
    for home in load_population_homes("crowd-v3"):
        assert home.spec.traits["leverage"] == 1.0, home.spec.code
        assert "leverage" not in home.spec.backstory, home.spec.code
        for sentence in TRADES_ON_CREDIT.finditer(home.life_facts + "\n" + home.life_story):
            assert re.search(r"without leverage", sentence[0]), (home.spec.code, sentence[0])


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


def test_every_memory_enters_oldest_first_and_a_cap_keeps_the_strongest():
    life = LifeFacts.model_validate({
        "age": 30, "gender": "x", "place": "x", "timezone": "UTC", "job": "x", "education": "x", "household": "x",
        "crypto_history": [{"year": 2021, "event": "x", "outcome": "x"}],
        "media_diet": [{"source": "x", "kind": "feed", "how_often": "x"}], "social_role": "regular",
        "day_plan": [{"start": "08:00", "end": "09:00", "what": "x"}, {"start": "10:00", "end": "11:00", "what": "y"}],
        "memories": [{"year": 2010, "text": "old strong", "salience": 5}, {"year": 2022, "text": "new strong", "salience": 5},
                     {"year": 2024, "text": "weak", "salience": 2}, {"year": 2015, "text": "middle", "salience": 4}],
    })
    assert prompt_memories(life) == ["2010: old strong", "2015: middle", "2022: new strong", "2024: weak"]
    assert prompt_memories(life, 3) == ["2010: old strong", "2015: middle", "2022: new strong"]


def test_a_written_life_writes_a_notebook_line_and_sees_every_past_line():
    from app.crowd.inputs import build_judgement_payload
    from app.crowd.population import LIFE_JOURNAL, TYPE_JOURNAL
    from app.finance.models import WalletState

    v3 = JudgementStack("crowd-v3").system_prompt(_persona("crowd-v3", "FOMO-08"))
    assert LIFE_JOURNAL in v3 and TYPE_JOURNAL not in v3 and "do not reuse" in v3
    assert "My notebook" in v3                          # the voice says how they write for themselves
    v2 = JudgementStack("crowd-v2").system_prompt(_persona("crowd-v2", "FOMO-08"))
    assert TYPE_JOURNAL in v2 and LIFE_JOURNAL not in v2

    lines = [f"line {i}" for i in range(5)]
    state = WalletState(cash_usd=100.0, units=0.0, equity_usd=100.0, journal=lines)
    persona = _persona("crowd-v3", "FOMO-08")
    assert build_judgement_payload(persona, state, {}, {}, None)["my_journal"] == lines
    assert build_judgement_payload(persona, state, {}, {}, None, life_written=True)["my_journal"] == lines
