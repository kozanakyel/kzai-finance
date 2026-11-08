"""Crowd analyst: payload shape, parsing, and the never-raise rule — free tier, mocked LLM."""
from __future__ import annotations

from datetime import date
from typing import Any

import pytest

from app.config.ai_settings import LLMModelServiceConfig
from app.crowd.analyst import build_analyst_payload, narrate_day
from app.crowd.analyst_prompt import CROWD_ANALYST_SYSTEM_PROMPT
from app.crowd.analyst_service import CrowdAnalystService
from app.crowd.models import CrowdRunRecord
from app.crowd.narrative import FIXED_DISCLAIMER
from app.crowd.wallets import initial_state
from app.finance.ledger import apply_order
from app.finance.models import ForcedFlow, MarketMakerBook, OrderSide, TradingLimits
from app.infra.llm.interfaces import IChatCompletionModel
from app.people.models import Persona, PersonaDayRecord, PersonaDecision


# narrate_day prices the call by provider_of(service), which reads the class name.
class _FakeOpenAIService(IChatCompletionModel):
    def __init__(self, reply: str | Exception) -> None:
        self.reply = reply
        self.calls: list[dict[str, Any]] = []

    async def create_chat_completion(self, **kwargs: Any) -> str:
        self.calls.append(kwargs)
        if isinstance(self.reply, Exception):
            raise self.reply
        return self.reply

    async def stream_chat_completion(self, *a, **k):  # pragma: no cover
        yield ""

    def get_last_usage(self) -> dict:
        return {"input_tokens": 3000, "output_tokens": 700}


def _service(reply) -> CrowdAnalystService:
    cfg = LLMModelServiceConfig(service=_FakeOpenAIService(reply), system_prompt=CROWD_ANALYST_SYSTEM_PROMPT,
                                model="gpt-5-mini", max_tokens=100, response_format={"type": "json_object"},
                                reasoning_effort="medium")
    return CrowdAnalystService(cfg)


def _day(run_id, code, arch, action, journal, price=50_000.0):
    persona = Persona(population_id="t", persona_code=code, symbol="BTCUSDT", archetype=arch,
                      model_provider="openai", model="gpt-5-nano", initial_cash_usd=10_000, initial_asset_fraction=0.5)
    spec = TradingLimits(archetype=arch, max_buy_pct_cash=90, max_sell_pct_holdings=100)
    before = initial_state(persona, price)
    dec = PersonaDecision(trigger="x" if action != "HOLD" else "none", action=OrderSide(action), size_pct=20 if action != "HOLD" else 0, journal=journal)
    after, order = apply_order(before, dec, price, spec, date(2026, 9, 17))
    return PersonaDayRecord(run_id=run_id, population_id="t", persona_code=code, symbol="BTCUSDT",
                            simulation_date=date(2026, 9, 17), archetype=arch, model="openai:gpt-5-nano",
                            state_before=before, decision=dec, order=order, state_after=after)


def _run(**over) -> CrowdRunRecord:
    base = dict(population_id="t", symbol="BTCUSDT", simulation_date=date(2026, 9, 17), close=50_000.0,
                buy_usd=1000, sell_usd=0, net_flow_usd=1000, gross_flow_usd=1000, crowd_equity_usd=20_000,
                flow_ratio=0.05, activity_ratio=0.05, heads_buy=1, heads_sell=0, heads_hold=1,
                headcount_herding=0.5, capital_herding=1.0, verdict="bullish", verdict_margin=0.01,
                market_maker=MarketMakerBook(inventory_units=-0.02, cash_usd=1001, equity_usd=1.0),
                forced_flows=[ForcedFlow(shock_pct=-3.0, forced_sell_usd=500, n_forced_sellers=1)],
                trap_side="longs_exposed",
                payload={"market": {"close": 50_000, "rsi": 55}, "sentiment": {"overall": 0.1}})
    base.update(over)
    return CrowdRunRecord(**base)


def test_payload_carries_numbers_full_sections_and_every_journal() -> None:
    run = _run()
    days = [_day(run.run_id, "FOMO-01", "fomo_trader", "BUY", "chasing +5%"),
            _day(run.run_id, "METH-01", "methodical_investor", "HOLD", "nothing fired")]
    digest = {"social_pulse": "Feed is euphoric. Second sentence reaches the analyst too.", "macro_economic": None}
    prev = _run(verdict="neutral", net_flow_usd=0, simulation_date=date(2026, 9, 16))
    p = build_analyst_payload(run, days, digest, prev)
    assert p["flows"]["verdict"] == "bullish" and p["trap_side"] == "longs_exposed"
    assert p["newspaper_headlines"] == {"social_pulse": "Feed is euphoric. Second sentence reaches the analyst too."}
    assert p["yesterday"]["verdict"] == "neutral"
    cohorts = {c["archetype"]: c for c in p["cohorts"]}
    assert cohorts["fomo_trader"]["buys"] == 1 and cohorts["methodical_investor"]["holds"] == 1
    assert cohorts["fomo_trader"]["buy_usd"] > 0 and cohorts["fomo_trader"]["net_usd"] == cohorts["fomo_trader"]["buy_usd"]
    assert cohorts["methodical_investor"]["net_usd"] == 0, "holders move no dollars"
    assert p["flows"]["flow_multiple"] == pytest.approx(5.0), "0.05 flow ratio over a 0.01 margin"
    assert p["notable_journals"][0]["code"] == "FOMO-01", "people who acted come first"
    assert p["market_maker"]["equity_change_usd"] == pytest.approx(1.0 - 1.0)
    assert p["market_maker"]["inventory_change_units"] == pytest.approx(-0.02 - prev.market_maker.inventory_units), "the book's side today, precomputed"
    assert p["flows"]["heads_total"] == run.n_personas
    assert len(p["notable_journals"]) == 2, "every journal line, none dropped"


async def test_service_parses_and_pins_the_disclaimer() -> None:
    svc = _service('{"market_maker_read":"book is short 0.02 BTC","game_theory_read":"longs exposed at -3%","crowd_read":"one chaser","what_changed":"first day","watch_tomorrow":"if -3%, FOMO-01 capitulation fires","disclaimer":"whatever"}')
    n = await svc.execute("{}")
    assert n.market_maker_read.startswith("book")
    assert n.watch_tomorrow == ["if -3%, FOMO-01 capitulation fires"]
    assert n.disclaimer == FIXED_DISCLAIMER
    assert svc.config.service.calls[-1]["reasoning_effort"] == "medium"


async def test_narrate_day_never_raises_and_prices_the_call() -> None:
    run = _run()
    days = [_day(run.run_id, "FOMO-01", "fomo_trader", "BUY", "in")]
    ok, cost = await narrate_day(run, days, None, None, service=_service('{"market_maker_read":"a","game_theory_read":"b","crowd_read":"c","what_changed":"d","watch_tomorrow":[]}'))
    assert ok.is_fallback is False and cost > 0
    bad, cost = await narrate_day(run, days, None, None, service=_service(RuntimeError("429 no credits")))
    assert bad.is_fallback is True and "429" in bad.fallback_reason and cost == 0.0


def test_payload_carries_the_day_story_when_the_run_has_one() -> None:
    story = {"date": "2026-09-17", "move_pct": -4.17, "previous_date": "2026-09-16", "candle_pct": 2.0,
             "tags": [{"code": "FOMO-01", "archetype": "fomo_trader", "pattern": "round_trip", "side": "SELL",
                       "usd": 900.0, "price": 81_243.46, "bought_price": 84_774.71, "bought_usd": 1000.0,
                       "loss_pct": -4.17, "by": "judgement"}],
             "counts": {"round_trip": 1}, "copied": {"FOMO-03": ["FOMO-01"]}}
    run = _run(payload={"market": {"close": 50_000}, "sentiment": {}, "day_story": story})
    p = build_analyst_payload(run, [], None, None)
    assert p["day_story"]["round_trips"][0]["bought_yesterday_at"] == 84_774.71
    assert p["day_story"]["copied"] == {"FOMO-03": ["FOMO-01"]}
    assert build_analyst_payload(_run(), [], None, None)["day_story"] is None
