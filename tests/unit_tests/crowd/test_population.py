"""Population builder (plan 015) — free tier."""
from __future__ import annotations

from collections import Counter

import pytest

from ai.config.crowd_config import (
    ARCHETYPE_SPECS,
    ARCHETYPE_TEMPLATES,
    DEFAULT_POPULATION_SIZE,
    MODEL_POOL_ORDER,
    TOTAL_CROWD_CAPITAL_USD,
    TRIGGER_TRAIT_KEYS,
    cohort_capital,
    head_counts,
)
from ai.config.simulation_config import DEFAULT_PERSONALITY_PROFILES
from ai.prompts.simulation.persona_prompts import PERSONA_SYSTEM_PROMPTS
from ai.services.crowd.population_builder import build_population, trigger_traits_for
from core.crowd import initial_state


def test_head_counts_follow_population_share_and_sum_exactly() -> None:
    counts = head_counts(DEFAULT_POPULATION_SIZE)
    assert sum(counts.values()) == DEFAULT_POPULATION_SIZE
    assert all(v >= 1 for v in counts.values())
    shares = {p.type.value: p.population_share for p in DEFAULT_PERSONALITY_PROFILES}
    biggest = max(shares, key=shares.get)
    assert counts[biggest] == max(counts.values())


def test_population_is_deterministic_and_money_matches_capital_share() -> None:
    a = build_population("btc-test", "BTCUSDT", seed=7)
    b = build_population("btc-test", "BTCUSDT", seed=7)
    assert [p.model_dump(exclude={"created_at"}) for p in a] == [p.model_dump(exclude={"created_at"}) for p in b]
    assert len(a) == DEFAULT_POPULATION_SIZE
    money = cohort_capital()
    by_arch = Counter()
    for p in a:
        by_arch[p.archetype] += p.initial_cash_usd
    for arch, total in money.items():
        assert by_arch[arch] == pytest.approx(total, rel=1e-6)
    assert sum(by_arch.values()) == pytest.approx(TOTAL_CROWD_CAPITAL_USD, rel=1e-6)


def test_every_cohort_spans_two_models_and_the_whale_is_on_the_first() -> None:
    pop = build_population("btc-test", "BTCUSDT")
    models_by_arch: dict[str, set[str]] = {}
    for p in pop:
        models_by_arch.setdefault(p.archetype, set()).add(p.model_key)
        assert p.model_key in MODEL_POOL_ORDER
    for arch, models in models_by_arch.items():
        n = sum(1 for p in pop if p.archetype == arch)
        if n >= 2:
            assert len(models) >= 2, arch
    whale = [p for p in pop if p.archetype == "whale_accumulator"]
    assert whale and all(w.model_key == MODEL_POOL_ORDER[0] for w in whale)


def test_codes_are_unique_and_prompts_and_specs_cover_every_archetype() -> None:
    pop = build_population("btc-test", "BTCUSDT")
    codes = [p.persona_code for p in pop]
    assert len(codes) == len(set(codes))
    for p in pop:
        assert p.archetype in PERSONA_SYSTEM_PROMPTS
        assert p.archetype in ARCHETYPE_SPECS
        assert p.reads, p.persona_code
        assert set(p.reads.values()) <= {"full", "headlines"}
        assert "loss_tolerance_pct" in p.traits and "backstory" in p.traits


def test_reading_depth_varies_inside_a_cohort() -> None:
    pop = build_population("btc-test", "BTCUSDT")
    fomo = [p for p in pop if p.archetype == "fomo_trader"]
    depths = {p.reads.get("market_analysis") for p in fomo}
    # nine FOMO traders at p(full)=0.4 — both depths appear with overwhelming probability
    assert len(depths) >= 2


def test_fomo_traders_draw_their_own_trigger_thresholds() -> None:
    pop = build_population("btc-test", "BTCUSDT")
    template = ARCHETYPE_TEMPLATES["fomo_trader"]
    fomo = [p for p in pop if p.archetype == "fomo_trader"]
    for p in fomo:
        for key, (lo, hi) in template.trigger_traits.items():
            assert lo <= p.traits[key] <= hi, (p.persona_code, key)
        # the backfill helper reproduces exactly what a fresh build mints
        assert trigger_traits_for(template, "btc-test", p.persona_code).items() <= p.traits.items()
    for key in template.trigger_traits:
        assert len({p.traits[key] for p in fomo}) > 1, key
    others = [p for p in pop if p.archetype != "fomo_trader"]
    assert not any(k in p.traits for p in others for k in TRIGGER_TRAIT_KEYS)


def test_thresholds_do_not_shift_the_rest_of_the_population(monkeypatch) -> None:
    with_thresholds = build_population("btc-test", "BTCUSDT")
    template = ARCHETYPE_TEMPLATES["fomo_trader"]
    monkeypatch.setitem(ARCHETYPE_TEMPLATES, "fomo_trader", template.model_copy(update={"trigger_traits": {}}))
    without = build_population("btc-test", "BTCUSDT")

    def strip(p):
        d = p.model_dump(exclude={"created_at"})
        d["traits"] = {k: v for k, v in d["traits"].items() if k not in TRIGGER_TRAIT_KEYS}
        return d

    assert [strip(p) for p in with_thresholds] == [strip(p) for p in without]


def test_payload_carries_own_thresholds_only_for_people_who_have_them() -> None:
    from ai.chains.crowd_simulation_chain import build_persona_payload

    pop = build_population("btc-test", "BTCUSDT")
    fomo = next(p for p in pop if p.archetype == "fomo_trader")
    meth = next(p for p in pop if p.archetype == "methodical_investor")
    me = build_persona_payload(fomo, initial_state(fomo, 80_000.0), {}, {}, None, None)["me"]
    assert {k: me[k] for k in TRIGGER_TRAIT_KEYS} == {k: fomo.traits[k] for k in TRIGGER_TRAIT_KEYS}
    me = build_persona_payload(meth, initial_state(meth, 80_000.0), {}, {}, None, None)["me"]
    assert not any(k in me for k in TRIGGER_TRAIT_KEYS)
