"""Pure shaping functions behind the three-page app (plan 016 stage 1). Free.

The loaders in ``app/services.py`` hit the database; these tests only exercise
the functions that turn stored rows into what the pages (and, in stage 3, the
API) render. No network, no DB, no model.
"""
from __future__ import annotations

from datetime import date, datetime, timedelta

import pytest

from app import services
from core.domain.crowd import (
    CrowdRunAudit,
    CrowdRunRecord,
    ForcedFlow,
    MarketMakerBook,
    OrderSide,
    Persona,
    PersonaDayRecord,
    PersonaDecision,
    PersonaOrder,
    PersonaRuleAudit,
    PersonaState,
)
from core.domain.entities import DailyPrice

pytestmark = pytest.mark.free

POP, SYM = "test-pop", "BTCUSDT"


def _run(day: date, generated_at: datetime, *, close: float = 100.0, equity: float = 1000.0,
         verdict: str = "neutral") -> CrowdRunRecord:
    return CrowdRunRecord(
        population_id=POP, symbol=SYM, simulation_date=day, generated_at=generated_at,
        close=close, crowd_equity_usd=equity, verdict=verdict, verdict_margin=0.05,
        flow_ratio=0.0123, heads_buy=10, heads_sell=6, heads_hold=20, trap_side="longs_exposed",
        market_maker=MarketMakerBook(equity_usd=-50.0, fee_income_usd=5.0),
        forced_flows=[ForcedFlow(shock_pct=5, forced_buy_usd=10), ForcedFlow(shock_pct=-5, forced_sell_usd=20, n_forced_sellers=2)],
    )


def _state(equity: float, pnl: float | None = None, journal: list[str] | None = None) -> PersonaState:
    return PersonaState(cash_usd=equity, btc_units=0.0, equity_usd=equity, unrealized_pnl_pct=pnl,
                        mood="anxious" if pnl is not None and pnl < -5 else "neutral",
                        journal=journal or [])


def _day(run: CrowdRunRecord, code: str, arch: str, before: float, after: float,
         side: OrderSide = OrderSide.HOLD, pnl: float | None = None) -> PersonaDayRecord:
    return PersonaDayRecord(
        run_id=run.run_id, population_id=POP, persona_code=code, symbol=SYM,
        simulation_date=run.simulation_date, archetype=arch, model="m",
        state_before=_state(before), decision=PersonaDecision(trigger="t", action=side, journal="wrote"),
        order=PersonaOrder(side=side, usd=-100.0 if side == OrderSide.SELL else 0.0, price=run.close),
        state_after=_state(after, pnl, journal=["old", "newest line"]),
    )


def _price(day: date, close: float) -> DailyPrice:
    return DailyPrice(date=day, open=close, high=close, low=close, close=close, volume=1.0,
                      price_change_pct=0.0, volatility=0.0)


D1, D2 = date(2026, 9, 17), date(2026, 9, 18)
T0 = datetime(2026, 9, 17, 18, 0)


def test_crowd_days_are_distinct_and_newest_first():
    runs = [_run(D1, T0), _run(D1, T0 + timedelta(hours=3)), _run(D2, T0 + timedelta(days=1))]
    assert services.crowd_days(runs) == [D2, D1]


def test_newest_run_takes_latest_generated_of_newest_day():
    late = _run(D2, T0 + timedelta(days=1, hours=3), verdict="bullish")
    runs = [_run(D1, T0), _run(D2, T0 + timedelta(days=1)), late]
    assert services.newest_run(runs) is late
    assert services.newest_run([]) is None


def test_verdict_line_carries_margin_heads_and_trap_side():
    line = services.verdict_line(_run(D1, T0, verdict="bearish"))
    assert "BEARISH" in line and "+1.23%" in line and "10/6/20" in line and "longs exposed" in line


def test_persona_rows_keep_none_pnl_and_sort_by_archetype_then_code():
    run = _run(D1, T0)
    days = [
        _day(run, "WHALE-01", "whale", 500, 480, OrderSide.SELL, pnl=-7.5),
        _day(run, "FOMO-02", "fomo", 100, 100),
        _day(run, "FOMO-01", "fomo", 100, 100),
    ]
    rows = services.persona_rows(days)
    assert [r["code"] for r in rows] == ["FOMO-01", "FOMO-02", "WHALE-01"]
    assert rows[0]["pnl_pct"] is None
    assert rows[2]["pnl_pct"] == -7.5 and rows[2]["action"] == "SELL" and rows[2]["mood"] == "anxious"
    assert rows[2]["order_usd"] == -100.0 and rows[2]["journal"] == "wrote"


def test_payoff_rows_sorted_by_shock():
    rows = services.payoff_rows(_run(D1, T0))
    assert [r["shock_pct"] for r in rows] == [-5, 5]
    assert rows[0]["forced_sell_usd"] == 20 and rows[0]["n_forced_sellers"] == 2


def test_equity_series_buy_and_hold_rides_close_from_crowd_start_equity():
    r1, r2 = _run(D1, T0, close=100, equity=1000), _run(D2, T0 + timedelta(days=1), close=110, equity=1020)
    # A second, older run on D2 must be ignored (latest run per day).
    stale = _run(D2, T0 + timedelta(days=1) - timedelta(hours=1), close=999, equity=1)
    days = [_day(r1, "A-01", "a", 600, 600), _day(r1, "B-01", "b", 400, 400),
            _day(r2, "A-01", "a", 600, 620), _day(r2, "B-01", "b", 400, 400)]
    series = services.equity_series([r1, stale, r2], days, [_price(D1, 100), _price(D2, 110)])
    assert series.dates == [D1, D2]
    assert series.crowd_equity == [1000, 1020]
    assert series.buy_and_hold_equity == pytest.approx([1000, 1100])
    assert series.mm_equity == [-50.0, -50.0]


def test_equity_series_falls_back_to_run_close_when_no_price_row():
    r1 = _run(D1, T0, close=100, equity=1000)
    series = services.equity_series([r1], [_day(r1, "A-01", "a", 1000, 1000)], prices=[])
    assert series.closes == [100] and series.buy_and_hold_equity == [1000]


def test_equity_series_empty():
    series = services.equity_series([], [], [])
    assert series.dates == [] and series.crowd_equity == []


def test_people_rows_join_latest_state_and_tolerate_missing():
    p_a = Persona(population_id=POP, persona_code="A-01", symbol=SYM, archetype="a",
                  model_provider="openai", model="m", traits={"backstory": "bs", "loss_tolerance_pct": 8.0},
                  reads={"macro": "full", "social": "headlines"}, initial_cash_usd=1000)
    p_b = Persona(population_id=POP, persona_code="B-01", symbol=SYM, archetype="b",
                  model_provider="groq", model="g", initial_cash_usd=500)
    run = _run(D1, T0)
    latest = {"A-01": _day(run, "A-01", "a", 1000, 950, OrderSide.SELL, pnl=-6.0)}
    rows = services.people_rows([p_b, p_a], latest)
    assert [r["code"] for r in rows] == ["A-01", "B-01"]
    a, b = rows
    assert a["equity_usd"] == 950 and a["pnl_pct"] == -6.0 and a["mood"] == "anxious"
    assert a["last_journal"] == "newest line" and a["as_of"] == D1
    assert b["equity_usd"] is None and b["mood"] is None and b["last_journal"] == "" and b["as_of"] is None
    assert services.reads_summary(a["reads"]) == "macro (full), social (headlines)"
    assert services.reads_summary({}) == "nothing"


def test_is_credible_uses_shared_floor():
    from ai.evaluation.crowd_record import CrowdTrackRecord

    small = CrowdTrackRecord(population_id=POP, symbol=SYM, n_runs=5, n_days_scored=5, first_day=D1, last_day=D2)
    big = small.model_copy(update={"n_days_scored": services.MIN_CREDIBLE_SAMPLE})
    assert not services.is_credible(small) and services.is_credible(big)


def test_services_imports_no_model_clients():
    """The $0 guarantee: the app's data layer never imports a chain or a model client."""
    import inspect

    source = inspect.getsource(services)
    forbidden = ("ai.chains", "ai.agents", "infra.llm", "import openai", "import groq", "langchain")
    imports = [line for line in source.splitlines() if line.lstrip().startswith(("import ", "from "))]
    assert not [line for line in imports if any(f in line for f in forbidden)], imports


def test_persona_rows_join_the_rule_check_and_leave_it_none_without_one():
    from app.queries import pick_run_audit, rule_check_view

    run = _run(D1, T0)
    days = [_day(run, "PANIC-02", "panic_seller", 100, 90, OrderSide.SELL), _day(run, "CAUT-01", "cautious", 100, 100)]
    items = [
        PersonaRuleAudit(persona_code="PANIC-02", archetype="panic_seller", llm_trigger="headline_shock",
                         llm_action=OrderSide.SELL, rule_trigger="none", alt_trigger="headline_shock",
                         alt_action=OrderSide.SELL, match=True),
    ]
    audit = CrowdRunAudit(run_id=run.run_id, population_id=POP, symbol=SYM, simulation_date=D1,
                          rule_version="018", n_evaluated=1, n_match=1, match_share=1.0, items=items)
    rows = {r["code"]: r for r in services.persona_rows(days, audit)}
    assert rows["PANIC-02"]["rule_trigger"] == "none / headline_shock" and rows["PANIC-02"]["rule_match"] is True
    assert rows["CAUT-01"]["rule_trigger"] is None and rows["CAUT-01"]["rule_match"] is None
    assert all(r["rule_match"] is None for r in services.persona_rows(days))

    other = audit.model_copy(update={"run_id": _run(D1, T0).run_id})
    older = audit.model_copy(update={"computed_at": datetime(2026, 1, 1), "n_match": 0})
    assert pick_run_audit([other, older, audit], run) is audit
    assert pick_run_audit([other], run) is None
    view = rule_check_view(audit)
    assert "items" not in view and view["summary"].startswith("rule table reproduces 1/1")
    assert rule_check_view(None) is None


def test_people_rows_carry_beliefs_recent_words_and_the_social_graph():
    """Plan 019 stage 7: the People page's new keys; everything is None or empty, never guessed."""
    from core.domain.crowd import PersonaBelief, PersonaMessage

    p_a = Persona(population_id=POP, persona_code="A-01", symbol=SYM, archetype="a", model_provider="openai", model="m",
                  initial_cash_usd=1000, subtype="feed_leader",
                  traits={"round": "A", "social": {"follows": ["B-01"], "friends": {"B-01": "sister"}, "groups": ["g"]},
                          "tools": {"read_feed": 2}})
    p_b = Persona(population_id=POP, persona_code="B-01", symbol=SYM, archetype="b", model_provider="groq", model="g", initial_cash_usd=500)
    beliefs = {"A-01": [PersonaBelief(persona_code="A-01", simulation_date=D2, text="I chase less.", from_fact="fact one")]}
    msgs = [PersonaMessage(simulation_date=D1, round="A", sender="A-01", kind="post", text="first"),
            PersonaMessage(simulation_date=D2, round="A", sender="A-01", kind="dm", recipient="B-01", text="second"),
            PersonaMessage(simulation_date=D2, round="evening", sender="B-01", kind="group", recipient="g", text="third")]
    a, b = services.people_rows([p_a, p_b], {}, beliefs, msgs)
    assert a["round"] == "A" and a["follows"] == ["B-01"] and a["friends"] == {"B-01": "sister"} and a["groups"] == ["g"]
    assert a["beliefs"] == [{"text": "I chase less.", "from_fact": "fact one", "date": D2}] and a["beliefs_as_of"] == D2
    assert [m["text"] for m in a["recent_messages"]] == ["first", "second"] and a["recent_messages"][1]["to"] == "B-01"
    assert b["beliefs"] == [] and b["beliefs_as_of"] is None and b["round"] is None and b["tools"] is None
    assert [m["kind"] for m in b["recent_messages"]] == ["group"]
    assert services.people_rows([p_a], {})[0]["recent_messages"] == [], "no messages handed in is no words, not an error"


def test_verdict_and_belief_lines_say_who_slept_and_what_was_believed():
    run = _run(D1, T0, verdict="bearish").model_copy(update={"heads_asleep": 7})
    assert "10/6/20 buy/sell/hold (7 asleep)" in services.verdict_line(run)
    assert "asleep" not in services.verdict_line(_run(D1, T0))
    assert services.belief_line(_run(D1, T0)) is None, "a checklist run has no belief block"
    believed = run.model_copy(update={"belief_balance": 0.42, "pent_up_buy_usd": 1200.0, "pent_up_sell_usd": 0.0,
                                      "payload": {"belief": {"heads_bullish": 14, "heads_bearish": 3, "heads_unclear": 2, "heads_no_read": 19}}})
    assert services.belief_line(believed) == "belief balance +0.42 · bullish/bearish/unclear/no read 14/3/2/19 · pent-up buy $1,200 sell $0"
    unmeasured = believed.model_copy(update={"belief_balance": None, "pent_up_buy_usd": None})
    assert services.belief_line(unmeasured).startswith("belief balance n/a") and "pent-up" not in services.belief_line(unmeasured)
