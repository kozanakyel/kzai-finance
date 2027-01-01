"""The read-only API over a fake store. Free: no DB, no network, no model.

Pins the contract the Monza site will build on: the bearer key, the shapes,
404s that say what is missing, the cache header, CORS for the site's origin,
and that the API package never imports a model client.
"""
from __future__ import annotations

import inspect
from datetime import date, datetime, timedelta
from uuid import UUID

import pytest
from fastapi.testclient import TestClient

from app.api import deps as api_deps
from app.api import main as api_main
from app.api.main import create_app
from app.config import settings as settings_module
from app.crowd.models import CrowdRunAudit, CrowdRunRecord, PersonaRuleAudit
from app.evaluation import crowd_record
from app.finance.models import (
    ForcedFlow,
    MarketMakerBook,
    Order,
    OrderSide,
    WalletState,
)
from app.market.models import DailyNewspaper, DailyPrice
from app.people.models import (
    Persona,
    PersonaDayRecord,
    PersonaDecision,
    PersonaToolCall,
)

pytestmark = pytest.mark.free

POP, SYM, KEY = "crowd-v1", "BTCUSDT", "test-key-123"
D1, D2 = date(2026, 9, 17), date(2026, 9, 18)
T0 = datetime(2026, 9, 17, 15, 5)


def _run(day, generated_at, **over) -> CrowdRunRecord:
    base = dict(
        population_id=POP, symbol=SYM, simulation_date=day, generated_at=generated_at, close=76_875.0,
        verdict="bullish", verdict_margin=0.01, flow_ratio=0.093, heads_buy=14, heads_sell=11, heads_hold=11,
        n_personas=2, n_called=2, crowd_equity_usd=10_000_000.0, trap_side="shorts_exposed",
        market_maker=MarketMakerBook(equity_usd=-10.0), forced_flows=[ForcedFlow(shock_pct=-5, forced_sell_usd=3.0)],
        payload={"market": {"rsi": 61.0}, "sentiment": {"overall": 0.07},
                 "narrative": {"crowd_read": "They bought.", "is_fallback": False, "model": "gpt-5-mini"},
                 "newspaper_sections_present": ["macro"]},
    )
    base.update(over)
    return CrowdRunRecord(**base)


def _pd(run, code, arch, equity, side=OrderSide.HOLD) -> PersonaDayRecord:
    st = WalletState(cash_usd=equity, units=0.0, equity_usd=equity, journal=["hi <there>"])
    return PersonaDayRecord(
        run_id=run.run_id, population_id=POP, persona_code=code, symbol=SYM, simulation_date=run.simulation_date,
        archetype=arch, model="openai:gpt-5-mini", state_before=st, decision=PersonaDecision(action=side, journal="j"),
        order=Order(side=side, price=run.close), state_after=st,
    )


class FakeStore:
    """Just enough of DataStore for app/api/queries.py, all awaitable."""

    def __init__(self):
        self.r1 = _run(D1, T0, verdict="neutral", heads_buy=0, heads_sell=0, heads_hold=2)
        self.r2 = _run(D2, T0 + timedelta(days=1))
        self.days = [_pd(self.r1, "A-01", "a", 100), _pd(self.r1, "B-01", "b", 100),
                     _pd(self.r2, "A-01", "a", 110, OrderSide.BUY), _pd(self.r2, "B-01", "b", 100)]
        self.personas = [Persona(population_id=POP, persona_code="A-01", symbol=SYM, archetype="a",
                                 model_provider="openai", model="gpt-5-mini", initial_cash_usd=100),
                         Persona(population_id=POP, persona_code="B-01", symbol=SYM, archetype="b",
                                 model_provider="groq", model="gpt-oss-20b", initial_cash_usd=100)]
        # A-01 judged on D2 with evidence and one tool call.
        self.days[2] = self.days[2].model_copy(update={
            "n_tool_calls": 1, "round": "A",
            "decision": PersonaDecision.model_validate({**self.days[2].decision.model_dump(),
                "trigger": "judgement", "prompt_version": "019", "read": "bullish", "read_note": "flows in",
                "conviction": "normal", "grounding_ok": True,
                "evidence": [{"source": "market.price_change_24h_pct", "value": 1.2}],
                "standing_orders": [{"kind": "stop", "pct": -8.0, "sell_pct": 50.0}],
            }),
        })
        self.tool_calls = [
            PersonaToolCall(run_id=self.r2.run_id, population_id=POP, persona_code="A-01", symbol=SYM,
                            simulation_date=D2, called_at=T0 + timedelta(days=1, minutes=2), tool="web_search",
                            arguments={"query": "bitcoin etf flows"}, result="third-party snippet text",
                            n_results=5, n_dropped_after_close=1, cost_usd=0.008),
            PersonaToolCall(run_id=UUID(int=7), population_id=POP, persona_code="B-01", symbol=SYM,
                            simulation_date=D2, tool="price_history", arguments={"days": 30}, result="older run"),
        ]
        self.calls = 0
        self.audit_error = False
        self.audits = [CrowdRunAudit(
            run_id=self.r2.run_id, population_id=POP, symbol=SYM, simulation_date=D2, rule_version="018",
            n_people=2, n_evaluated=2, n_match=2, match_share=1.0, n_can_buy=2, n_can_sell=1, cash_share=0.9,
            items=[PersonaRuleAudit(persona_code="A-01", archetype="a", llm_action=OrderSide.BUY,
                                    llm_trigger="momentum_chase", rule_trigger="momentum_chase",
                                    rule_action=OrderSide.BUY, match=True)],
        )]

    async def fetch_all_crowd_runs(self, population_id, symbol):
        self.calls += 1
        return [self.r1, self.r2] if (population_id, symbol) == (POP, SYM) else []

    async def fetch_crowd_runs(self, population_id, symbol, start, end):
        return [r for r in [self.r1, self.r2] if start <= r.simulation_date <= end and population_id == POP]

    async def fetch_persona_days(self, run_id: UUID):
        return [d for d in self.days if d.run_id == run_id]

    async def fetch_population_days(self, population_id, symbol):
        return list(self.days)

    async def fetch_all_prices(self, symbol):
        mk = lambda d, c: DailyPrice(date=d, open=c, high=c, low=c, close=c, volume=1, price_change_pct=0, volatility=0)
        return [mk(D1, 76_000.0), mk(D2, 76_875.0)]

    async def fetch_personas(self, population_id):
        return list(self.personas) if population_id == POP else []

    async def list_populations(self, symbol):
        return [POP]

    async def fetch_latest_persona_states(self, population_id, symbol, before):
        return {"A-01": self.days[2], "B-01": self.days[3]}

    async def fetch_crowd_run_audits(self, population_id, symbol, start, end):
        if self.audit_error:
            raise RuntimeError("relation crowd_run_audits does not exist")
        return [a for a in self.audits if start <= a.simulation_date <= end]

    # Words and beliefs; a store without them is tolerated by the loaders.
    async def fetch_persona_messages(self, population_id, symbol, start, end):
        from app.society.models import PersonaMessage
        if population_id == POP and start <= D2 <= end:
            return [PersonaMessage(run_id=self.r2.run_id, population_id=POP, symbol=SYM, simulation_date=D2, round="A",
                                   sender="A-01", kind="post", text="Adding <here>."),
                    PersonaMessage(run_id=self.r2.run_id, population_id=POP, symbol=SYM, simulation_date=D2, round="A",
                                   sender="A-01", kind="dm", recipient="B-01", text="Read it.")]
        return []

    async def fetch_persona_tool_calls(self, population_id, symbol, day):
        return [c for c in self.tool_calls if population_id == POP and c.simulation_date == day]

    async def fetch_latest_persona_beliefs(self, population_id, symbol):
        from app.people.models import PersonaBelief
        if population_id != POP:
            return {}
        return {"A-01": [PersonaBelief(run_id=self.r2.run_id, population_id=POP, persona_code="A-01", symbol=SYM,
                                       simulation_date=D2, text="I chase less.", from_fact="0 of my 1 buys were above my entry 7 days later.")]}

    async def fetch_persona_beliefs(self, population_id, symbol, start, end):
        latest = await self.fetch_latest_persona_beliefs(population_id, symbol)
        return [b for rows in latest.values() for b in rows if start <= b.simulation_date <= end]

    async def fetch_newspapers(self, symbol, start, end):
        if start <= D2 <= end:
            return [DailyNewspaper(date=D2, generated_at=T0, digest={"macro": "Fed held.", "social": None},
                                   payload={"raw": "x" * 5000}, sources_ok=5, sources_total=6, warnings=["w"])]
        return []


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr(settings_module.settings, "kzai_api_key", KEY)
    monkeypatch.setattr(settings_module.settings, "api_cache_seconds", 60)
    monkeypatch.setattr(settings_module.settings, "api_cors_origins", ["https://kzai.org"])
    monkeypatch.setattr(api_deps, "settings", settings_module.settings)
    monkeypatch.setattr(api_main, "settings", settings_module.settings)
    store = FakeStore()

    async def factory():
        return store

    with TestClient(create_app(store_factory=factory)) as c:
        c.store = store
        yield c


AUTH = {"Authorization": f"Bearer {KEY}"}


def test_health_is_open_and_only_says_the_process_answers(client):
    r = client.get("/health")
    assert r.status_code == 200
    body = r.json()
    assert set(body) == {"status", "version", "server_time"} and body["status"] == "ok"
    assert "Cache-Control" not in r.headers


def test_health_never_touches_the_store():
    # The Docker healthcheck calls /health every minute; the store read it used to make
    # (every stored run, payload included) was most of the Supabase egress (2026-10-26).
    class Tripwire:
        def __getattr__(self, name):
            raise AssertionError(f"/health read the store: {name}")

    async def factory():
        return Tripwire()

    with TestClient(create_app(store_factory=factory)) as c:
        assert c.get("/health").json()["status"] == "ok"


def test_an_explicit_population_is_taken_as_given_even_when_empty(client):
    r = client.get("/crowd/latest/BTCUSDT", params={"population": "crowd-v9"}, headers=AUTH)
    assert r.status_code == 404 and "crowd-v9" in r.json()["detail"]
    assert client.get("/crowd/latest/BTCUSDT", headers=AUTH).json()["run"]["population_id"] == POP


def test_every_data_route_needs_the_bearer_key(client):
    for path in ("/crowd/latest/BTCUSDT", "/crowd/days/BTCUSDT/2026-09-18", "/crowd/record/BTCUSDT", "/crowd/people/BTCUSDT", "/newspaper/BTCUSDT/2026-09-18",
                 "/crowd/messages/BTCUSDT/2026-09-18", "/crowd/beliefs/BTCUSDT",
                 "/crowd/tool-calls/BTCUSDT/2026-09-18", "/crowd/scorecard/BTCUSDT"):
        assert client.get(path).status_code == 401, path
        assert client.get(path, headers={"Authorization": "Bearer wrong"}).status_code == 401, path
        assert client.get(path, headers=AUTH).status_code == 200, path


def test_unset_key_closes_the_api(client, monkeypatch):
    monkeypatch.setattr(settings_module.settings, "kzai_api_key", "")
    assert client.get("/crowd/latest/BTCUSDT", headers=AUTH).status_code == 503
    assert client.get("/health").status_code == 200


def test_latest_returns_the_newest_day_and_its_line(client):
    body = client.get("/crowd/latest/BTCUSDT", headers=AUTH).json()
    assert body["run"]["simulation_date"] == "2026-09-18"
    assert "BULLISH" in body["verdict_line"] and body["n_days_stored"] == 2
    assert "trap" not in body["verdict_line"]


def test_day_carries_people_and_no_analyst_or_matrix(client):
    r = client.get("/crowd/days/BTCUSDT/2026-09-18", headers=AUTH)
    body = r.json()
    assert body["n_runs_stored"] == 1
    assert [p["code"] for p in body["people"]] == ["A-01", "B-01"]
    assert body["people"][0]["action"] == "BUY" and body["people"][0]["pnl_pct"] is None
    assert not {"narrative", "has_note", "payoff_matrix"} & body.keys(), "removed on 2026-11-23"
    # An older day still carries what it stored: its anchor hashes these run fields.
    assert body["run"]["trap_side"] == "shorts_exposed" and body["run"]["forced_flows"][0]["shock_pct"] == -5
    assert r.headers["Cache-Control"] == "private, max-age=60"


def test_a_day_splits_its_flow_beside_the_run_and_never_inside_it(client, monkeypatch):
    """The day's seal is made from ``run``, so a derived figure must stay next to it."""
    assert client.get("/crowd/days/BTCUSDT/2026-09-17", headers=AUTH).json()["flow_split"] is None, "crowd-v1 kept no order source"
    monkeypatch.setattr(crowd_record, "POPULATIONS_WITHOUT_ORDER_SOURCE", frozenset())
    own, ruled = client.store.days[2], client.store.days[3]
    client.store.days[2] = own.model_copy(update={"order": Order(side=OrderSide.BUY, usd=1_000, price=1)})
    client.store.days[3] = ruled.model_copy(update={
        "order": Order(side=OrderSide.SELL, usd=-200_000, price=1),
        "decision": PersonaDecision(action=OrderSide.SELL, trigger="stop_loss", order_source="reflex")})
    body = client.get("/crowd/days/BTCUSDT/2026-09-18", headers=AUTH).json()
    split = body["flow_split"]
    assert split["own"]["net_usd"] == 1_000 and split["automatic"]["net_usd"] == -200_000
    assert [r["rule"] for r in split["rules"]] == ["stop_loss"]
    assert (split["verdict"], split["own_verdict"], split["automatic_changed_verdict"]) == ("bearish", "neutral", True)
    assert body["run"] == client.store.r2.model_dump(mode="json"), "the stored run travels as it was stored"


def test_missing_day_and_paper_are_404_with_a_reason(client):
    r = client.get("/crowd/days/BTCUSDT/2026-01-01", headers=AUTH)
    assert r.status_code == 404 and "2026-01-01" in r.json()["detail"]
    assert client.get("/newspaper/BTCUSDT/2026-01-01", headers=AUTH).status_code == 404
    assert client.get("/crowd/latest/BTCUSDT", headers=AUTH, params={"population": "nope"}).status_code == 404


def test_record_has_denominators_credibility_and_equity_series(client):
    body = client.get("/crowd/record/BTCUSDT", headers=AUTH).json()
    rec = body["record"]
    assert rec["n_days_scored"] == 2 and rec["verdict_n"] == 1 and rec["corr_activity_absret"] is None
    assert body["is_credible"] is False and body["min_credible_sample"] == 30
    assert body["equity"]["dates"] == ["2026-09-17", "2026-09-18"]
    assert body["equity"]["crowd_equity"] == [10_000_000.0, 10_000_000.0]
    assert body["equity"]["flow_ratios"] == [0.093, 0.093]


def test_scorecard_lists_each_crowd_with_calls_by_sign_and_the_money(client):
    body = client.get("/crowd/scorecard/BTCUSDT", headers=AUTH).json()
    assert body["symbol"] == SYM and body["live_population"] == POP
    (card,) = body["crowds"]
    # D1 was neutral and the next close did not move: scored, not a call, flat; D2 waits for its next close.
    assert card["days_scored"] == 1 and card["calls"] == {"neutral": 1}
    assert card["directional"]["n"] == 0 and card["neutral"] == {"n": 1, "flat": 1, "band_pct": 1.0}
    assert card["days"][0]["hit"] is None and card["money"]["crowd_pnl_pct"] is not None


def test_people_join_latest_wallets(client):
    body = client.get("/crowd/people/BTCUSDT", headers=AUTH).json()
    assert body["as_of"] == "2026-09-18" and [p["code"] for p in body["people"]] == ["A-01", "B-01"]
    assert body["people"][0]["equity_usd"] == 110 and body["people"][0]["last_journal"] == "hi <there>"


def test_newspaper_omits_the_raw_payload(client):
    body = client.get("/newspaper/BTCUSDT/2026-09-18", headers=AUTH).json()
    assert body["digest"] == {"macro": "Fed held.", "social": None}
    assert body["sections_present"] == ["macro"] and body["sources_ok"] == 5 and "payload" not in body


def test_cache_absorbs_repeated_reads(client):
    before = client.store.calls
    client.get("/crowd/latest/BTCUSDT", headers=AUTH)
    after_first = client.store.calls
    # The first read resolves the population (the empty default, then the one with runs)
    # and loads the latest run; everything, the resolution included, is cached after that.
    assert after_first == before + 3
    client.get("/crowd/latest/BTCUSDT", headers=AUTH)
    assert client.store.calls == after_first


def test_cors_allows_the_site_origin_only(client):
    ok = client.options("/crowd/latest/BTCUSDT", headers={"Origin": "https://kzai.org",
                                                  "Access-Control-Request-Method": "GET",
                                                  "Access-Control-Request-Headers": "authorization"})
    assert ok.status_code == 200 and ok.headers["access-control-allow-origin"] == "https://kzai.org"
    other = client.get("/health", headers={"Origin": "https://evil.example"})
    assert "access-control-allow-origin" not in other.headers


def test_api_imports_no_model_clients():
    import app.api.deps  # noqa: F401

    for mod in (api_main, api_deps):
        lines = [l for l in inspect.getsource(mod).splitlines() if l.lstrip().startswith(("import ", "from "))]
        assert not [l for l in lines if any(f in l for f in ("app.crowd.chain", "app.people.agent", "app.market.newspaper", "_service", "app.infra.llm", "openai", "groq"))], lines


def test_day_carries_the_rule_check_and_survives_a_database_without_it(client):
    body = client.get("/crowd/days/BTCUSDT/2026-09-18", headers=AUTH).json()
    assert body["rule_check"]["match_share"] == 1.0 and "items" not in body["rule_check"]
    assert body["rule_check"]["summary"].startswith("rule table reproduces 2/2 decisions")
    people = {p["code"]: p for p in body["people"]}
    assert people["A-01"]["rule_trigger"] == "momentum_chase" and people["A-01"]["rule_match"] is True
    assert people["B-01"]["rule_match"] is None

    client.store.audit_error = True
    other = client.get("/crowd/days/BTCUSDT/2026-09-17", headers=AUTH).json()
    assert other["rule_check"] is None and len(other["people"]) == 2


def test_messages_beliefs_and_people_keys_are_only_added(client):
    """The day's words and the beliefs travel; a day without them is an empty list."""
    msgs = client.get("/crowd/messages/BTCUSDT/2026-09-18", headers=AUTH).json()
    assert [(m["from"], m["kind"], m["to"]) for m in msgs["messages"]] == [("A-01", "post", None), ("A-01", "dm", "B-01")]
    assert msgs["messages"][0]["text"] == "Adding <here>." and msgs["date"] == "2026-09-18"
    assert client.get("/crowd/messages/BTCUSDT/2026-09-17", headers=AUTH).json()["messages"] == []
    beliefs = client.get("/crowd/beliefs/BTCUSDT", headers=AUTH).json()
    assert beliefs["start"] is None and [b["code"] for b in beliefs["beliefs"]] == ["A-01"]
    assert beliefs["beliefs"][0]["from_fact"].startswith("0 of my 1 buys")
    ranged = client.get("/crowd/beliefs/BTCUSDT", headers=AUTH, params={"start": "2026-09-01", "end": "2026-09-17"}).json()
    assert ranged["beliefs"] == [] and ranged["end"] == "2026-09-17"
    day = client.get("/crowd/days/BTCUSDT/2026-09-18", headers=AUTH).json()
    assert len(day["messages"]) == 2 and day["belief_line"] is None, "a checklist run has no belief block"
    person = client.get("/crowd/people/BTCUSDT", headers=AUTH).json()["people"][0]
    assert person["beliefs"][0]["text"] == "I chase less." and person["recent_messages"][0]["kind"] == "post"
    assert person["follows"] == [] and person["round"] is None and person["last_journal"] == "hi <there>", "old keys stay"


def test_day_rows_carry_the_judgement_and_old_rows_stay_empty(client):
    """Read, conviction and evidence travel, so the site never has to guess them."""
    people = {p["code"]: p for p in client.get("/crowd/days/BTCUSDT/2026-09-18", headers=AUTH).json()["people"]}
    a = people["A-01"]
    assert (a["prompt_version"], a["read"], a["conviction"], a["grounding_ok"], a["n_tool_calls"]) == ("019", "bullish", "normal", True, 1)
    assert a["evidence"] == [{"source": "market.price_change_24h_pct", "quote": None, "value": 1.2}]
    assert a["standing_orders"] == [{"kind": "stop", "pct": -8.0, "sell_pct": 50.0}] and a["read_note"] == "flows in"
    b = people["B-01"]
    assert (b["prompt_version"], b["read"], b["conviction"], b["grounding_ok"]) == ("018", None, None, None)
    assert b["evidence"] == [] and b["standing_orders"] == [] and b["n_tool_calls"] == 0, "nobody judged: empty, not invented"


def test_tool_calls_list_the_query_and_count_but_never_the_result_text(client):
    body = client.get("/crowd/tool-calls/BTCUSDT/2026-09-18", headers=AUTH).json()
    assert body["date"] == "2026-09-18" and body["population"] == POP
    assert [(c["code"], c["tool"]) for c in body["tool_calls"]] == [("A-01", "web_search")], "only the day's newest run"
    call = body["tool_calls"][0]
    assert call["arguments"] == {"query": "bitcoin etf flows"} and call["n_results"] == 5 and call["n_dropped_after_close"] == 1
    assert "result" not in call and "third-party" not in str(body)
    assert client.get("/crowd/tool-calls/BTCUSDT/2026-09-17", headers=AUTH).json()["tool_calls"] == []
    missing = client.get("/crowd/tool-calls/BTCUSDT/2026-09-01", headers=AUTH)
    assert missing.status_code == 404 and "no crowd run stored" in missing.json()["detail"]


def test_every_path_names_a_registered_coin(client):
    assert client.get("/crowd/latest/btcusdt", headers=AUTH).status_code == 200, "lower case is the same coin"
    missing = client.get("/crowd/latest/NOPEUSDT", headers=AUTH)
    assert missing.status_code == 404 and "NOPEUSDT" in missing.json()["detail"]
    assert client.get("/crowd/latest", headers=AUTH).status_code == 404, "a path without a coin does not exist"


def test_day_story_is_recomputed_from_the_stored_rows(client):
    body = client.get("/crowd/story/BTCUSDT/2026-09-18", headers=AUTH).json()
    assert body["date"] == "2026-09-18" and body["symbol"] == SYM
    story = body["story"]
    assert set(story["counts"]) >= {"round_trip", "chased_green", "followed_leader"}
    assert story["move_pct"] == round((76_875.0 / 76_875.0 - 1) * 100, 2), "close to close against the day before"
    assert story["previous_date"] == "2026-09-17"
    assert client.get("/crowd/story/BTCUSDT/2026-09-16", headers=AUTH).status_code == 404
    assert client.get("/crowd/story/BTCUSDT/2026-09-18").status_code == 401
