"""Crowd tables round-trip against the real database (plan 015) — db tier, rolled back.

Uses the NullPool ``db_session`` fixture; nothing persists past the test.
"""
from __future__ import annotations

from datetime import date, datetime, timedelta

from core.crowd import apply_order, initial_state
from core.domain.crowd import (
    ArchetypeSpec,
    CrowdRunRecord,
    ForcedFlow,
    MarketMakerBook,
    OrderSide,
    Persona,
    PersonaDayRecord,
    PersonaDecision,
)
from infra.db.repositories import CrowdRunRepository, PersonaRepository

POP = "test-pop-rollback"
SYM = "BTCUSDT"
SPEC = ArchetypeSpec(archetype="fomo_trader", max_buy_pct_cash=90, max_sell_pct_holdings=100)


def _persona(code="FOMO-01") -> Persona:
    return Persona(
        population_id=POP, persona_code=code, symbol=SYM, archetype="fomo_trader",
        model_provider="openai", model="gpt-5-nano", reasoning_effort="low",
        traits={"loss_tolerance_pct": 5.0, "backstory": "test"}, reads={"social_pulse": "full"},
        initial_cash_usd=1000.0, initial_btc_fraction=0.2,
    )


def _run(day: date, generated_at: datetime) -> CrowdRunRecord:
    return CrowdRunRecord(
        population_id=POP, symbol=SYM, simulation_date=day, generated_at=generated_at,
        mode="replay", close=50_000.0, n_personas=1, n_called=1, n_fallback=0,
        buy_usd=100, sell_usd=0, net_flow_usd=100, gross_flow_usd=100, crowd_equity_usd=1000,
        flow_ratio=0.1, activity_ratio=0.1, heads_buy=1, heads_sell=0, heads_hold=0,
        headcount_herding=1.0, capital_herding=1.0, crowd_implied_move_pct=5.0,
        verdict="bullish", verdict_margin=0.01,
        market_maker=MarketMakerBook(inventory_btc=-0.002, cash_usd=100, equity_usd=0.0),
        forced_flows=[ForcedFlow(shock_pct=-3.0, forced_sell_usd=10.0)], trap_side="none",
        cost_usd=0.0002, warnings=["w"], payload={"k": 1},
    )


def _day(run: CrowdRunRecord, persona: Persona, journal: str) -> PersonaDayRecord:
    before = initial_state(persona, run.close)
    after, order = apply_order(
        before, PersonaDecision(trigger="momentum_chase", action=OrderSide.BUY, size_pct=10, journal=journal),
        run.close, SPEC, run.simulation_date,
    )
    return PersonaDayRecord(
        run_id=run.run_id, population_id=POP, persona_code=persona.persona_code, symbol=SYM,
        simulation_date=run.simulation_date, archetype=persona.archetype, model=persona.model_key,
        state_before=before, input_hash="a" * 64,
        decision=PersonaDecision(trigger="momentum_chase", action=OrderSide.BUY, size_pct=10, journal=journal),
        order=order, state_after=after, latency_s=1.0, tokens_in=10, tokens_out=5, cost_usd=0.0001,
    )


async def test_personas_upsert_and_fetch(db_session) -> None:
    repo = PersonaRepository(db_session)
    await repo.upsert_many([_persona(), _persona("FOMO-02")])
    rows = await repo.fetch_population(POP)
    assert [r.persona_code for r in rows] == ["FOMO-01", "FOMO-02"]
    assert rows[0].traits["loss_tolerance_pct"] == 5.0
    assert rows[0].reads == {"social_pulse": "full"}
    # Upsert again with a changed model: no duplicate, value updated.
    changed = _persona().model_copy(update={"model": "gpt-5-mini"})
    await repo.upsert_many([changed])
    rows = await repo.fetch_population(POP)
    assert len(rows) == 2 and rows[0].model == "gpt-5-mini"
    assert POP in await repo.list_populations(SYM)


async def test_crowd_run_is_append_only_and_latest_state_wins(db_session) -> None:
    prepo = PersonaRepository(db_session)
    persona = _persona()
    await prepo.upsert_many([persona])
    repo = CrowdRunRepository(db_session)

    d1 = date(2026, 1, 5)
    early = _run(d1, datetime(2026, 1, 5, 18, 0))
    late = _run(d1, datetime(2026, 1, 5, 21, 0))
    await repo.append_run(early, [_day(early, persona, "first run")])
    await repo.append_run(late, [_day(late, persona, "second run")])

    runs = await repo.fetch_runs(POP, SYM, d1, d1)
    assert len(runs) == 2, "two runs of one day must both survive"
    assert runs[0].forced_flows[0].forced_sell_usd == 10.0
    assert runs[0].market_maker.inventory_btc == -0.002

    days = await repo.fetch_persona_days(late.run_id)
    assert len(days) == 1 and days[0].decision.journal == "second run"
    assert days[0].order.side == OrderSide.BUY
    assert days[0].state_after.journal == ["second run"]

    latest = await repo.fetch_latest_states(POP, SYM, d1 + timedelta(days=1))
    assert latest["FOMO-01"].decision.journal == "second run", "the later run of the day carries forward"
    assert await repo.fetch_latest_states(POP, SYM, d1) == {}, "strictly before the date"

    all_days = await repo.fetch_days_for_population(POP, SYM)
    assert len(all_days) == 2
