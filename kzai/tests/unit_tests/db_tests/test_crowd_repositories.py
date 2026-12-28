"""Crowd tables round-trip against the real database — db tier, rolled back.

Uses the NullPool ``db_session`` fixture; nothing persists past the test.
"""
from __future__ import annotations

from datetime import date, datetime, timedelta

from app.crowd.models import CrowdRunRecord
from app.crowd.wallets import initial_state
from app.finance.ledger import apply_order
from app.finance.models import ForcedFlow, MarketMakerBook, OrderSide, TradingLimits
from app.infra.db.repositories import CrowdRunRepository, PersonaRepository
from app.people.models import Persona, PersonaDayRecord, PersonaDecision, PersonaStopView

POP = "test-pop-rollback"
SYM = "BTCUSDT"
SPEC = TradingLimits(archetype="fomo_trader", max_buy_pct_cash=90, max_sell_pct_holdings=100)


def _persona(code="FOMO-01") -> Persona:
    return Persona(
        population_id=POP, persona_code=code, symbol=SYM, archetype="fomo_trader",
        model_provider="openai", model="gpt-5-nano", reasoning_effort="low",
        traits={"loss_tolerance_pct": 5.0, "backstory": "test"}, reads={"social_pulse": "full"},
        initial_cash_usd=1000.0, initial_asset_fraction=0.2,
    )


def _run(day: date, generated_at: datetime) -> CrowdRunRecord:
    return CrowdRunRecord(
        population_id=POP, symbol=SYM, simulation_date=day, generated_at=generated_at,
        mode="replay", close=50_000.0, n_personas=1, n_called=1, n_fallback=0,
        buy_usd=100, sell_usd=0, net_flow_usd=100, gross_flow_usd=100, crowd_equity_usd=1000,
        flow_ratio=0.1, activity_ratio=0.1, heads_buy=1, heads_sell=0, heads_hold=0,
        headcount_herding=1.0, capital_herding=1.0, crowd_implied_move_pct=5.0,
        verdict="bullish", verdict_margin=0.01,
        market_maker=MarketMakerBook(inventory_units=-0.002, cash_usd=100, equity_usd=0.0),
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
    # A person minted before folders has NULL home columns; a synced
    # one carries subtype, home_path and card_hash, and they round-trip.
    assert rows[0].subtype is None and rows[0].home_path is None and rows[0].card_hash is None
    homed = _persona("FOMO-02").model_copy(update={"subtype": "feed_leader", "home_path": f"{POP}/FOMO-02", "card_hash": "c" * 64})
    await repo.upsert_many([homed])
    rows = await repo.fetch_population(POP)
    back = next(r for r in rows if r.persona_code == "FOMO-02")
    assert (back.subtype, back.home_path, back.card_hash) == ("feed_leader", f"{POP}/FOMO-02", "c" * 64)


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
    assert runs[0].market_maker.inventory_units == -0.002

    days = await repo.fetch_persona_days(late.run_id)
    assert len(days) == 1 and days[0].decision.journal == "second run"
    assert days[0].order.side == OrderSide.BUY
    assert days[0].state_after.journal == ["second run"]

    latest = await repo.fetch_latest_states(POP, SYM, d1 + timedelta(days=1))
    assert latest["FOMO-01"].decision.journal == "second run", "the later run of the day carries forward"
    assert await repo.fetch_latest_states(POP, SYM, d1) == {}, "strictly before the date"

    all_days = await repo.fetch_days_for_population(POP, SYM)
    assert len(all_days) == 2


async def test_tool_calls_are_append_only_and_read_back_per_day(db_session) -> None:
    """A replay re-reads the live day's searches; a duplicate id is ignored."""
    from app.people.models import PersonaToolCall

    persona = _persona()
    await PersonaRepository(db_session).upsert_many([persona])
    repo = CrowdRunRepository(db_session)
    d1 = date(2026, 1, 7)
    run = _run(d1, datetime(2026, 1, 7, 0, 17))
    await repo.append_run(run, [_day(run, persona, "tooled")])
    call = PersonaToolCall(run_id=run.run_id, population_id=POP, persona_code="FOMO-01", symbol=SYM, simulation_date=d1,
                           tool="web_search", arguments={"query": "etf flows"}, result='[{"title": "T"}]', n_results=1,
                           n_dropped_after_close=2, cost_usd=0.008)
    await repo.append_tool_calls([call, call.model_copy(update={"tool": "read_section", "arguments": {"name": "macro_economic"}, "result": "text", "id": __import__("uuid").uuid4()})])
    await repo.append_tool_calls([call])          # same id again: no duplicate
    rows = await repo.fetch_tool_calls(POP, SYM, d1)
    assert [r.tool for r in rows] == ["web_search", "read_section"]
    assert rows[0].arguments == {"query": "etf flows"} and rows[0].n_dropped_after_close == 2 and rows[0].cost_usd == 0.008
    assert await repo.fetch_tool_calls(POP, SYM, d1 + timedelta(days=1)) == []


async def test_stop_views_are_append_only_and_leave_the_day_untouched(db_session) -> None:
    persona = _persona()
    run = _run(date(2026, 1, 5), datetime(2026, 1, 5, 21))
    repo = CrowdRunRepository(db_session)
    await PersonaRepository(db_session).upsert_many([persona])
    await repo.append_run(run, [_day(run, persona, "kept")])
    before = await repo.fetch_persona_days(run.run_id)
    view = PersonaStopView(
        run_id=run.run_id, population_id=POP, persona_code="FOMO-01", symbol=SYM, simulation_date=run.simulation_date,
        archetype="fomo_trader", model=persona.model_key, rule="stop_loss", would_have_looked=False,
        wallet=initial_state(persona, run.close),
        decision=PersonaDecision(trigger="judgement", action=OrderSide.HOLD, outlook_tomorrow="down", plan="wait"),
        tool_calls=[{"tool": "price_history", "arguments": {"days": 7}}], input_hash="b" * 64, cost_usd=0.004,
    )
    await repo.append_stop_views([view])
    await repo.append_stop_views([view.model_copy(update={"rule": "rewritten"})])
    day = run.simulation_date
    assert await repo.fetch_stop_views(POP, SYM, day, day) == [view]
    assert await repo.fetch_stop_views(POP, SYM, date(2026, 1, 6), date(2026, 1, 9)) == []
    assert await repo.fetch_persona_days(run.run_id) == before


async def test_messages_are_append_only_and_read_back_by_day_range(db_session) -> None:
    """The words of a day are tomorrow's feed; a duplicate id is ignored;
    ``heads_asleep`` and ``persona_days.round`` round-trip."""
    from app.society.models import PersonaMessage

    persona = _persona()
    await PersonaRepository(db_session).upsert_many([persona])
    repo = CrowdRunRepository(db_session)
    d1 = date(2026, 1, 8)
    run = _run(d1, datetime(2026, 1, 8, 0, 17)).model_copy(update={"heads_asleep": 1})
    day = _day(run, persona, "talked").model_copy(update={"round": "A"})
    await repo.append_run(run, [day])
    post = PersonaMessage(run_id=run.run_id, population_id=POP, symbol=SYM, simulation_date=d1, round="A",
                          sender="FOMO-01", kind="post", text="Adding. Don't fade this.")
    dm = post.model_copy(update={"id": __import__("uuid").uuid4(), "kind": "dm", "recipient": "CAUT-04", "text": "Read the suit."})
    group = post.model_copy(update={"id": __import__("uuid").uuid4(), "round": "evening", "kind": "group", "recipient": "fomo-chat", "text": "Evening take."})
    await repo.append_messages([post, dm, group])
    await repo.append_messages([post])            # same id again: no duplicate
    rows = await repo.fetch_messages(POP, SYM, d1, d1)
    assert [(r.kind, r.recipient) for r in rows] == [("post", None), ("dm", "CAUT-04"), ("group", "fomo-chat")]
    assert rows[0].run_id == run.run_id and rows[0].grounded is True
    assert await repo.fetch_messages(POP, SYM, d1 + timedelta(days=1), d1 + timedelta(days=1)) == []
    back = (await repo.fetch_runs(POP, SYM, d1, d1))[0]
    assert back.heads_asleep == 1
    assert (await repo.fetch_persona_days(run.run_id))[0].round == "A"


async def test_beliefs_are_append_only_and_the_newest_reflection_is_current(db_session) -> None:
    """Two Sundays of beliefs both survive; the latest date per person is current."""
    from app.people.models import PersonaBelief

    persona = _persona()
    await PersonaRepository(db_session).upsert_many([persona])
    repo = CrowdRunRepository(db_session)
    sunday1, sunday2 = date(2026, 1, 11), date(2026, 1, 18)
    run1, run2 = _run(sunday1, datetime(2026, 1, 12, 0, 17)), _run(sunday2, datetime(2026, 1, 19, 0, 17))
    await repo.append_run(run1, [_day(run1, persona, "w1")])
    await repo.append_run(run2, [_day(run2, persona, "w2")])
    first = PersonaBelief(run_id=run1.run_id, population_id=POP, persona_code="FOMO-01", symbol=SYM, simulation_date=sunday1,
                          text="Chasing cost me.", from_fact="0 of my 2 buys were above my entry 7 days later.", note="ouch")
    second = first.model_copy(update={"id": __import__("uuid").uuid4(), "run_id": run2.run_id, "simulation_date": sunday2,
                                      "text": "I wait for a close above the high.", "note": None})
    third = second.model_copy(update={"id": __import__("uuid").uuid4(), "text": "Smaller size."})
    await repo.append_beliefs([first, second, third])
    await repo.append_beliefs([first])            # same id again: no duplicate
    assert len(await repo.fetch_beliefs(POP, SYM, sunday1, sunday2)) == 3
    latest = await repo.fetch_latest_beliefs(POP, SYM)
    assert [b.text for b in latest["FOMO-01"]] == ["I wait for a close above the high.", "Smaller size."]
    assert latest["FOMO-01"][0].from_fact == first.from_fact and latest["FOMO-01"][0].note is None
    assert (await repo.fetch_beliefs(POP, SYM, sunday1, sunday1))[0].note == "ouch"


async def test_audit_upserts_per_run_and_version_and_round_trips(db_session) -> None:
    """The audit is derived, so a recompute replaces the row
    instead of adding a second one, while a second rule version sits beside it."""
    from app.crowd.models import CrowdRunAudit, PersonaRuleAudit

    persona = _persona()
    await PersonaRepository(db_session).upsert_many([persona])
    repo = CrowdRunRepository(db_session)
    d1 = date(2026, 1, 6)
    run = _run(d1, datetime(2026, 1, 6, 0, 17))
    await repo.append_run(run, [_day(run, persona, "audited")])

    item = PersonaRuleAudit(
        persona_code="FOMO-01", archetype="fomo_trader", model="openai:gpt-5-nano",
        llm_trigger="momentum_chase", llm_action=OrderSide.BUY,
        rule_trigger="none", rule_action=OrderSide.HOLD, match=False, can_buy=True, can_sell=False,
    )
    audit = CrowdRunAudit(
        run_id=run.run_id, population_id=POP, symbol=SYM, simulation_date=d1, rule_version="018",
        n_people=1, n_evaluated=1, n_match=0, match_share=0.0, n_rule_trades=0, n_llm_trades=1,
        n_can_buy=1, n_can_sell=0, cash_share=None, items=[item],
    )
    await repo.upsert_audit(audit)
    await repo.upsert_audit(audit.model_copy(update={"n_match": 1, "match_share": 1.0}))
    await repo.upsert_audit(audit.model_copy(update={"rule_version": "015"}))

    rows = await repo.fetch_audits(POP, SYM, d1, d1)
    assert sorted(r.rule_version for r in rows) == ["015", "018"]
    current = next(r for r in rows if r.rule_version == "018")
    assert current.match_share == 1.0 and current.n_match == 1, "the recompute replaced the row"
    assert current.cash_share is None, "unmeasured stays null"
    assert current.items[0].llm_action == OrderSide.BUY and current.items[0].match is False
    assert await repo.fetch_audits(POP, SYM, d1 + timedelta(days=1), d1 + timedelta(days=2)) == []
