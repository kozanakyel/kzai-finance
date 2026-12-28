"""The scored record by sub-type, net of deposits, with asleep rows — free tier, pure."""
from __future__ import annotations

from datetime import date, datetime

import pytest

from app.crowd.models import CrowdRunRecord
from app.evaluation.crowd_record import evaluate_crowd
from app.finance.models import MarketMakerBook, Order, OrderSide, WalletState
from app.market.models import DailyPrice
from app.people.models import Persona, PersonaDayRecord, PersonaDecision

pytestmark = pytest.mark.free
POP, SYM = "crowd-v2", "BTCUSDT"
D1, D2 = date(2026, 10, 5), date(2026, 10, 6)


def _run(day: date, close: float) -> CrowdRunRecord:
    return CrowdRunRecord(population_id=POP, symbol=SYM, simulation_date=day, generated_at=datetime(day.year, day.month, day.day, 3),
                          close=close, verdict="neutral", verdict_margin=0.01, market_maker=MarketMakerBook())


def _day(run, code, arch, before, after, *, side=OrderSide.HOLD, deposit=0.0, source="decision", asleep=False):
    def mk(eq, dep):
        return WalletState(cash_usd=eq, units=0.0, equity_usd=eq, deposits_total_usd=dep)

    return PersonaDayRecord(run_id=run.run_id, population_id=POP, persona_code=code, symbol=SYM, simulation_date=run.simulation_date,
                            archetype=arch, model="m", state_before=mk(before + deposit, deposit),
                            decision=PersonaDecision(trigger="x", action=side, order_source=source, asleep=asleep),
                            order=Order(side=side, usd=0.0, price=run.close), state_after=mk(after, deposit), deposit_usd=deposit)


def _persona(code, arch, subtype=None):
    return Persona(population_id=POP, persona_code=code, symbol=SYM, archetype=arch, model_provider="openai", model="m",
                   initial_cash_usd=100, subtype=subtype)


def test_subtype_cohorts_sit_beside_the_archetype_table_and_are_net_of_deposits() -> None:
    r1, r2 = _run(D1, 100.0), _run(D2, 110.0)
    days = [
        _day(r1, "CAUT-01", "cautious_investor", 100, 100), _day(r2, "CAUT-01", "cautious_investor", 100, 104, deposit=4.0, source="schedule", side=OrderSide.BUY),
        _day(r1, "CAUT-04", "cautious_investor", 200, 200), _day(r2, "CAUT-04", "cautious_investor", 200, 210, asleep=True, source="asleep"),
        _day(r1, "FOMO-01", "fomo_trader", 50, 50), _day(r2, "FOMO-01", "fomo_trader", 50, 45),
    ]
    personas = [_persona("CAUT-01", "cautious_investor", "capital_preserver"), _persona("CAUT-04", "cautious_investor", "regulatory_worrier"),
                _persona("FOMO-01", "fomo_trader")]       # FOMO-01 has no sub-type: archetype table only
    prices = [DailyPrice(date=d, open=c, high=c, low=c, close=c, volume=1, price_change_pct=0, volatility=0) for d, c in ((D1, 100.0), (D2, 110.0))]
    report = evaluate_crowd([r1, r2], days, prices, personas=personas)
    by_arch = {c.archetype: c for c in report.cohorts}
    assert by_arch["cautious_investor"].n_personas == 2 and by_arch["cautious_investor"].subtype is None
    assert by_arch["cautious_investor"].deposits_usd == 4.0 and by_arch["cautious_investor"].pnl_usd == 10.0, "the deposit is not a gain"
    assert by_arch["cautious_investor"].n_asleep == 1 and by_arch["cautious_investor"].n_reflex_orders == 1
    subs = {c.subtype: c for c in report.subtype_cohorts}
    assert set(subs) == {"capital_preserver", "regulatory_worrier"}
    assert subs["capital_preserver"].pnl_usd == 0.0 and subs["capital_preserver"].pnl_pct == 0.0, "104 end − 100 start − 4 deposit"
    assert subs["regulatory_worrier"].pnl_pct == 5.0 and subs["regulatory_worrier"].n_asleep == 1
    assert all(c.archetype == "cautious_investor" for c in report.subtype_cohorts)
    assert report.n_asleep == 1 and report.crowd_deposits_usd == 4.0 and report.crowd_pnl_pct == pytest.approx((359 - 350 - 4) / 350 * 100, abs=1e-3)
    # Without personas the sub-type table is empty, never guessed, and the archetype table is unchanged.
    bare = evaluate_crowd([r1, r2], days, prices)
    assert bare.subtype_cohorts == [] and bare.cohorts == report.cohorts


def test_the_record_notes_what_own_decisions_alone_would_read() -> None:
    r1, r2 = _run(D1, 100.0), _run(D2, 110.0)
    r1 = r1.model_copy(update={"crowd_equity_usd": 10_000, "verdict": "bearish"})
    r2 = r2.model_copy(update={"crowd_equity_usd": 10_000, "verdict": "bullish"})
    stop = _day(r1, "A", "panic_seller", 100, 100, side=OrderSide.SELL, source="reflex")
    own = _day(r2, "A", "panic_seller", 100, 100, side=OrderSide.BUY)
    stop = stop.model_copy(update={"order": Order(side=OrderSide.SELL, usd=-500, price=100)})
    own = own.model_copy(update={"order": Order(side=OrderSide.BUY, usd=500, price=110)})
    report = evaluate_crowd([r1, r2], [stop, own], [])
    assert report.own_verdicts == {D1: "neutral", D2: "bullish"}
    assert (r1.verdict, r2.verdict) == ("bearish", "bullish"), "the stored verdicts are only read"


def test_a_population_without_order_sources_gets_no_note() -> None:
    run = _run(D1, 100.0).model_copy(update={"population_id": "crowd-v1", "crowd_equity_usd": 100})
    assert evaluate_crowd([run], [_day(run, "A", "panic_seller", 100, 100)], []).own_verdicts == {}
