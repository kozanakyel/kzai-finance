import hmac
import json
from datetime import date, datetime, timezone

import httpx
import pytest

from app.api.main import app
from app.config.settings import settings
from app.workflows.deterministic.daily_mail import field_notes as desk, flow

DAY = date(2031, 12, 30)
RAW = dict(run=dict(heads_buy=1, heads_sell=0, heads_hold=0, flow_ratio=.004, verdict="neutral",
                    run_id="close-id", population_id="crowd-v3"),
           people=[dict(name="PRIVATE", evidence=[dict(source="my_pages.coin_news", quote="PRIVATE")] * 2)])
MAIL = dict(title="BTC at the close",
            note="BTC had {BTC.buyers} buyers at the close. The count includes completed orders and measures what the simulated crowd did today, separately from its views on tomorrow.")


def item(coin):
    slot = "{" + coin + ".buyers}"
    return dict(headline="Trading at the close", dek=f"The simulation recorded {slot} buyers.",
                story_type="orders", sources=[])


async def paper(endpoint, day, symbol):
    return "", dict(date=str(day) if symbol == "BTCUSDT" else "2026-12-29",
                    headlines=dict(coin_news=dict(headline="Market update")))


@pytest.mark.parametrize("mode", ["normal", "repaired", "partial", "timeout"])
async def test_routes(monkeypatch, mode):
    calls = []

    async def request(key, prompt, payload):
        calls.append(key)
        assert "PRIVATE" not in payload
        markets = json.loads(payload)["markets"]
        assert markets["BTC"]["news"]["coin_news"]["citing"] == 1
        assert not markets["SOL"]["news"]
        if mode == "timeout":
            raise TimeoutError
        rejected = json.loads(payload).get("rejected")
        if rejected is not None:
            assert list(rejected) == ["SOL"] and "not a figure of this market" in rejected["SOL"]["problem"]
        if key == "flash" or mode == "repaired" and rejected:
            return json.dumps(dict(SOL=item("SOL")))
        return json.dumps(dict(MAIL=MAIL, BTC=item("BTC"), SOL=item("SOL" if mode == "normal" else "BTC")))

    monkeypatch.setattr(desk, "kzai_get", paper)
    monkeypatch.setattr(desk.night_note, "request", request)
    monkeypatch.setattr(desk.night_note, "routes", lambda: ["haiku", "flash"])
    opening, source, pages = await desk.edition(DAY, [(s, RAW, [], None) for s in ("BTCUSDT", "SOLUSDT")])
    if mode == "timeout":
        assert "1 buyer and 0 sellers" in pages["BTC"]["dek"]
    # A rejected item goes back to its own writer once before the next route is tried.
    assert calls == dict(normal=["haiku"], repaired=["haiku"] * 2, partial=["haiku", "haiku", "flash"], timeout=["haiku", "flash"])[mode]
    assert pages["BTC"]["source"] == source == ("template" if mode == "timeout" else "haiku")
    assert pages["SOL"]["source"] == ("flash" if mode == "partial" else source)
    assert bool(opening) == (mode != "timeout")


def close(people, rules=(), own=(0, 0)):
    """A stored close: ``people`` as (archetype, action, order_source, outlook), figures in dollars."""
    acts = [p[1] for p in people]
    auto = dict(buy=sum(r["buy_usd"] for r in rules), sell=sum(r["sell_usd"] for r in rules))
    own = dict(n_buys=acts.count("BUY") - sum(r["n_buys"] for r in rules), buy_usd=own[0],
               n_sells=acts.count("SELL") - sum(r["n_sells"] for r in rules), sell_usd=own[1])
    buy, sell = own["buy_usd"] + auto["buy"], own["sell_usd"] + auto["sell"]
    run = dict(heads_buy=acts.count("BUY"), heads_sell=acts.count("SELL"), heads_hold=acts.count("HOLD"),
               flow_ratio=0, verdict="neutral", buy_usd=buy, sell_usd=sell, net_flow_usd=buy - sell)
    return dict(run=run, flow_split=dict(own=own, rules=list(rules)), messages=[],
                people=[dict(archetype=a, action=b, order_source=c, outlook_tomorrow=d, evidence=[]) for a, b, c, d in people])


async def packed(monkeypatch, raw, paper):
    async def get(endpoint, day, symbol):
        return "", dict(date=str(day), **paper)

    monkeypatch.setattr(desk, "kzai_get", get)
    base = desk.editor.aggregates(DAY, [("BTCUSDT", raw, [], None)])["BTC"]
    return dict(BTC=await desk.packet(DAY, "BTCUSDT", raw, base))


def copy(headline, dek, sources=()):
    return dict(headline=headline, dek=dek, story_type="orders", sources=list(sources))


STOPS = dict(rule="stop_loss", n_buys=0, buy_usd=0, n_sells=2, sell_usd=98203.24)
QUIET = [("whale_accumulator", "HOLD", "decision", "down")] * 13


async def test_copy_says_who_traded_and_only_true_absolutes(monkeypatch):
    raw = close([("fomo_trader", "SELL", "reflex", None)] * 2 + QUIET, [STOPS])
    packets = await packed(monkeypatch, raw, dict(headlines=None, digest=None))
    page = desk.render("BTC", copy("{BTC.stopsellers} stop-losses sold. Nobody else traded.",
                                   "Automatic stop-loss orders sold {BTC.stopsold}. All {BTC.held} who made a decision chose to hold."), packets)
    assert page["headline"] == "Two stop-losses sold. Nobody else traded."
    assert page["dek"] == "Automatic stop-loss orders sold about $98,000. All 13 who made a decision chose to hold."
    for headline in ("Nobody traded.", "Everyone held on tight.", "Direct holders stayed put", "Voluntary orders stood still"):
        with pytest.raises(ValueError):
            desk.render("BTC", copy(headline, "Automatic orders sold {BTC.sold}."), packets)


async def test_a_fresh_order_withdraws_the_absolutes(monkeypatch):
    raw = close([("fomo_trader", "SELL", "reflex", None)] * 2 + [("fomo_trader", "BUY", "decision", "up")] * 3 + QUIET,
                [STOPS], own=(1_250_000, 0))
    packet = (await packed(monkeypatch, raw, dict(headlines=None, digest=None)))["BTC"]
    assert packet["absolutes"] == ["all {BTC.buyers} buyers were FOMO traders"]
    assert packet["facts"]["freshbought"] == "about $1.2 million" and "freshsellers" not in packet["facts"]


async def test_front_page_reaches_the_editor_as_the_paper_said_it(monkeypatch):
    raw = close(QUIET)
    raw["people"][0]["evidence"] = [dict(source="my_pages.front_page", quote="PRIVATE")]
    packets = await packed(monkeypatch, raw, dict(headlines=dict(front_page=dict(headline="Oil jumps")), digest={}))
    assert packets["BTC"]["news"] == dict(front_page=dict(headline="Oil jumps", citing=1))
    dek = "The paper led with a jump in oil. {BTC.down} investors expected a fall."
    assert desk.render("BTC", copy("Nobody traded.", dek, ["front_page"]), packets)["sections"] == dict(front_page=1)
    # News is always the paper's, and the paper always has a section behind it.
    for words, sources in ((dek, []), (dek.replace("The paper led with a jump in oil.", "Oil jumped."), ["front_page"])):
        with pytest.raises(ValueError):
            desk.render("BTC", copy("Nobody traded.", words, sources), packets)
    # Without a stored headline the first item stands in, as it does for the cover.
    first = await packed(monkeypatch, raw, dict(headlines=dict(front_page=None),
                                                digest=dict(front_page="**Oil jumps.** Brent rose. [AP]\n\nSecond.")))
    assert first["BTC"]["news"]["front_page"]["headline"] == "Oil jumps"


async def test_outbox_and_http(monkeypatch):
    attempts = []

    async def market(day, symbol):
        return symbol, RAW, [], None

    async def send(mail, tag):
        attempts.append(mail)
        return "PRIVATE" if len(attempts) == 2 else None

    monkeypatch.setattr(flow, "_market", market)
    monkeypatch.setattr(flow, "mail_owner", send)
    monkeypatch.setattr(flow, "symbols", lambda: ["BTCUSDT"])
    monkeypatch.setattr(flow, "compose", lambda *a, **kw: dict(subject="PRIVATE"))
    monkeypatch.setattr(desk.night_note, "routes", lambda: [])
    monkeypatch.setattr(settings, "daily_mail_auto", True)
    monkeypatch.setattr(settings, "kirke_api_key", "desk")
    token = hmac.digest(b"desk", b"kzai.org/field-notes/read/v1", "sha256").hex()
    now = datetime(2031, 12, 31, 23, 59, tzinfo=timezone.utc)
    url = f"/field-notes/BTCUSDT/{DAY}"
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
        assert (await client.get(url)).status_code == 401
        assert (await client.get(url, headers={"Authorization": "Bearer desk"})).status_code == 401
        client.headers["Authorization"] = "Bearer " + token
        assert (await flow.run_if_due(now))[0]["status"] == "pending"
        response = await client.get(url)
        assert response.status_code == 200 and "PRIVATE" not in response.text
        assert response.json()["run_id"] == "close-id"
        assert (await client.get(url.replace("BTC", "ETH"))).status_code == 404
        assert (await flow.run_if_due(now))[0]["status"] == "sent"
        assert (await client.get(url)).json() == response.json()
        assert attempts[0] == attempts[1]


def test_outlooks_match_fresh_actions_only():
    people = [dict(action=a, order_source=s, outlook_tomorrow=o) for a, s, o in [
        ("BUY", "decision", "down"), ("BUY", "decision", "unsure"),
        ("BUY", "decision", None), ("BUY", "schedule", "up"),
        ("SELL", "decision", "up"), ("SELL", "reflex", "down"),
        ("HOLD", "decision", "flat"), ("HOLD", "asleep", "down")]]
    facts = desk.figures(dict(run={}, people=people), {})
    assert facts["buygroup"] == 3 and facts["buydown"] == facts["buyunsure"] == 1
    assert facts["sellgroup"] == facts["sellup"] == 1
    assert facts["holdgroup"] == facts["holdflat"] == 1
    assert not {"buyup", "selldown", "holddown"} & facts.keys()
    packets = {"BTC": dict(facts=facts, absolutes=[], news={})}
    note = copy("{BTC.buydown} of {BTC.buygroup} buyers expected a fall", "The rest did not say they expected a fall.")
    assert desk.render("BTC", note, packets)["headline"] == "One of three buyers expected a fall"
    with pytest.raises(ValueError):
        desk.render("BTC", dict(note, headline="{BTC.buyup} expected a rise"), packets)


def test_parse_answer_accepts_only_one_object():
    wrapped = '```json\n{"BTC": {}}\n```'
    assert desk.parse_answer(wrapped) == desk.parse_answer('{"BTC": {}}')
    for invalid in ("[]", "comment " + wrapped, wrapped + wrapped):
        with pytest.raises(ValueError):
            desk.parse_answer(invalid)
