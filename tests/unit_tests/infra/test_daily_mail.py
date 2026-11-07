"""The daily result email: send policy, subject shapes, escaping. Free: no network."""
from __future__ import annotations

from datetime import date, datetime

import pytest

from core.crowd.models import CrowdRunAudit, CrowdRunRecord, ForcedFlow, MarketMakerBook
from infra.services.daily_mail import compose_daily_mail, send_daily_mail, should_send

pytestmark = pytest.mark.free

DAY = date(2026, 9, 18)


def _record(**over) -> CrowdRunRecord:
    base = dict(
        population_id="crowd-v1", symbol="BTCUSDT", simulation_date=DAY, generated_at=datetime(2026, 9, 18, 15, 5),
        close=76_875.0, verdict="neutral", verdict_margin=0.01, heads_buy=0, heads_sell=0, heads_hold=36,
        n_personas=36, n_called=36, n_fallback=0, crowd_equity_usd=10_000_000.0, trap_side="shorts_exposed",
        market_maker=MarketMakerBook(), forced_flows=[ForcedFlow(shock_pct=-5, forced_sell_usd=327_588.97, n_forced_sellers=13)],
        cost_usd=0.0304,
        payload={
            "market": {"price_change_24h_pct": 0.96, "price_change_7d_pct": 4.1, "rsi": 61.2, "vol_regime": "normal"},
            "narrative": {
                "market_maker_read": "The book carried no <position>.", "game_theory_read": "Forced buying at +3%.",
                "crowd_read": "Everyone stayed put; ETF outflow ~$295.98M.", "what_changed": "first day",
                "watch_tomorrow": ["If price gaps -3%, 2 sellers fire."], "disclaimer": "Simulated analysis only.",
                "model": "gpt-5-mini", "is_fallback": False,
            },
        },
    )
    base.update(over)
    return CrowdRunRecord(**base)


def test_send_policy_is_quiet_on_an_all_skipped_retry():
    assert should_send({"BTCUSDT:prices": "ok", "BTCUSDT:sentiment": "skipped", "BTCUSDT:crowd": "skipped"}) is False
    assert should_send({"BTCUSDT:prices": "ok", "BTCUSDT:crowd": "ok"}) is True
    assert should_send({"BTCUSDT:prices": "ok", "BTCUSDT:paper": "failed", "BTCUSDT:crowd": "skipped"}) is True
    assert should_send({"BTCUSDT:crowd": "ran-but-not-persisted"}) is True


def test_result_subject_carries_verdict_heads_and_trap_side():
    mail = compose_daily_mail(DAY, "BTCUSDT", {"BTCUSDT:prices": "ok", "BTCUSDT:crowd": "ok"}, _record())
    assert mail.kind == "result"
    assert mail.subject == "KZAI BTCUSDT 2026-09-18 · NEUTRAL · buy/sell/hold 0/0/36 · shorts exposed"
    assert "Market maker. The book carried no <position>." in mail.text
    assert "Watch tomorrow" in mail.text and "forced sell $327,589 (13)" in mail.text
    # HTML is escaped, the dollar amount survives verbatim, and the trap side reads as words
    assert "&lt;position&gt;" in mail.html and "<position>" not in mail.html
    assert "~$295.98M" in mail.html and "shorts exposed" in mail.html


def test_asleep_heads_and_posts_are_in_the_subject_and_the_body():
    """Plan 019 stage 5: who did not look is counted, never hidden; the day's words are quoted."""
    record = _record(heads_asleep=13, heads_hold=23, payload={**_record().payload, "n_messages": 2,
                     "top_posts": [{"code": "FOMO-03", "round": "A", "text": "Adding. Don't fade this."}]})
    mail = compose_daily_mail(DAY, "BTCUSDT", {"BTCUSDT:crowd": "ok"}, record)
    assert "buy/sell/hold 0/0/23/asleep 13 · shorts exposed" in mail.subject
    assert "asleep 13" in mail.text and "Said: FOMO-03 (A): \"Adding. Don't fade this.\"" in mail.text
    assert "Adding. Don&#x27;t fade this." in mail.html or "Adding. Don't fade this." in mail.html
    quiet = compose_daily_mail(DAY, "BTCUSDT", {"BTCUSDT:crowd": "ok"}, _record())
    assert "/asleep" not in quiet.subject and "Said: n/a" in quiet.text, "a run before stage 5 says n/a, not silence"


def test_verdict_line_prints_the_magnitude_not_the_margin_alone():
    neutral = compose_daily_mail(DAY, "BTCUSDT", {"BTCUSDT:crowd": "ok"}, _record(flow_ratio=0.002))
    assert "NEUTRAL · net flow +0.20% of equity · inside the ±1% margin" in neutral.text
    cohorts = [
        {"archetype": "fomo_trader", "n": 9, "buys": 9, "sells": 0, "holds": 0, "buy_usd": 700_000.0, "sell_usd": 0.0, "net_usd": 700_000.0},
        {"archetype": "cautious_investor", "n": 11, "buys": 0, "sells": 11, "holds": 0, "buy_usd": 0.0, "sell_usd": 67_584.0, "net_usd": -67_584.0},
        {"archetype": "whale_accumulator", "n": 1, "buys": 0, "sells": 0, "holds": 1, "buy_usd": 0.0, "sell_usd": 0.0, "net_usd": 0.0},
    ]
    rec = _record(verdict="bullish", flow_ratio=0.0907, net_flow_usd=929_513.0, heads_buy=14, heads_sell=11, heads_hold=11,
                  payload={**_record().payload, "cohort_flows": cohorts})
    mail = compose_daily_mail(DAY, "BTCUSDT", {"BTCUSDT:crowd": "ok"}, rec)
    assert "VERDICT BULLISH · net buyer +9.07% of equity · 9.1× the ±1% margin" in mail.text
    assert "Net flow +$929,513" in mail.text
    assert "Net flow by cohort" in mail.text and "cautious_investor" in mail.text and "net -$67,584" in mail.text
    assert "who supplied the verdict" in mail.html and "+$700,000" in mail.html and "-$67,584" in mail.html
    assert "margin 1%" not in mail.text and "margin 1%" not in mail.html


def test_failed_step_turns_the_same_mail_into_the_alert():
    mail = compose_daily_mail(DAY, "BTCUSDT", {"BTCUSDT:prices": "ok", "BTCUSDT:paper": "failed", "BTCUSDT:crowd": "ok"}, _record())
    assert mail.kind == "failed" and mail.subject.startswith("FAILED · KZAI BTCUSDT 2026-09-18 · paper=failed")
    assert "Something failed." in mail.html and "ANALYST NOTE" in mail.text  # the note still rides along


def test_no_record_is_a_failure_even_when_steps_look_fine():
    mail = compose_daily_mail(DAY, "BTCUSDT", {"BTCUSDT:crowd": "ok"}, None)
    assert mail.kind == "failed" and "no crowd run stored" in mail.subject
    assert "No crowd run was stored" in mail.text


def test_fallbacks_and_warnings_prefix_warn():
    rec = _record(n_fallback=3, warnings=["3 persona call(s) failed and were recorded as HOLD (is_fallback)"])
    mail = compose_daily_mail(DAY, "BTCUSDT", {"BTCUSDT:crowd": "ok"}, rec)
    assert mail.kind == "warn" and mail.subject.startswith("WARN · KZAI")
    assert "Warnings" in mail.html and "fallbacks 3" in mail.text


def test_missing_note_is_said_not_invented():
    rec = _record(payload={"market": {}, "narrative": {"is_fallback": True, "fallback_reason": "timeout"}})
    mail = compose_daily_mail(DAY, "BTCUSDT", {"BTCUSDT:crowd": "ok"}, rec)
    assert "Analyst note unavailable: timeout" in mail.text
    rec2 = _record(payload={"market": {}})
    assert "No analyst note stored" in compose_daily_mail(DAY, "BTCUSDT", {"BTCUSDT:crowd": "ok"}, rec2).text


async def test_send_is_a_no_op_without_recipient_or_key(monkeypatch):
    from core.config import settings as settings_module
    from infra.services.resend_service import ResendService

    mail = compose_daily_mail(DAY, "BTCUSDT", {"BTCUSDT:crowd": "ok"}, _record())
    monkeypatch.setattr(settings_module.settings, "daily_mail_to", "")
    assert await send_daily_mail(mail, ResendService(api_key="re_x")) is None
    monkeypatch.setattr(settings_module.settings, "daily_mail_to", "someone@example.org")
    assert await send_daily_mail(mail, ResendService(api_key="")) is None


def test_reflex_fills_and_deposits_are_printed_as_what_they_are():
    """Plan 019 stage 2: orders no model placed, and new cash, beside the heads."""
    quiet = compose_daily_mail(DAY, "BTCUSDT", {"BTCUSDT:crowd": "ok"}, _record())
    assert "Reflexes: no standing order fired · no deposits" in quiet.text
    rec = _record(n_reflex_orders=2, deposits_usd=1234.6, payload={
        **_record().payload,
        "reflex_fills": [{"code": "FOMO-03", "name": "take_profit", "source": "reflex", "side": "SELL", "usd": -4200.0},
                         {"code": "METH-01", "name": "dca", "source": "schedule", "side": "BUY", "usd": 900.0}],
    })
    mail = compose_daily_mail(DAY, "BTCUSDT", {"BTCUSDT:crowd": "ok"}, rec)
    assert "Reflexes: 2 standing-order fill(s): FOMO-03 take_profit -$4,200, METH-01 dca +$900 · deposits $1,235" in mail.text
    assert ">Reflexes</td>" in mail.html
    assert mail.subject == quiet.subject, "reflexes never change the verdict line"


def test_rule_check_sits_beside_the_heads_and_is_never_guessed():
    """Plan 019 stage 0: the share of the day a fixed rule table reproduces, and who
    could trade at all, printed next to the head count."""
    record = _record()
    audit = CrowdRunAudit(
        run_id=record.run_id, population_id="crowd-v1", symbol="BTCUSDT", simulation_date=DAY,
        rule_version="018", n_people=36, n_evaluated=36, n_match=36, match_share=1.0,
        n_can_buy=28, n_can_sell=36, cash_share=0.4795,
    )
    with_audit = compose_daily_mail(DAY, "BTCUSDT", {"BTCUSDT:crowd": "ok"}, record, audit)
    assert "Rule check: rule table reproduces 36/36 decisions (100%) · checklist 018" in with_audit.text
    assert "cash 48% of equity" in with_audit.text
    assert ">Rule check</td>" in with_audit.html and "could buy 28/36 · could sell 36/36" in with_audit.html
    without = compose_daily_mail(DAY, "BTCUSDT", {"BTCUSDT:crowd": "ok"}, record)
    assert "Rule check: not computed for this run" in without.text
    assert without.subject == with_audit.subject, "the audit never changes the verdict line"


def _day(code: str, archetype: str, side: str, source: str = "decision", asleep: bool = False):
    from uuid import uuid4

    from core.crowd.models import OrderSide, PersonaDayRecord, PersonaDecision, PersonaOrder, PersonaState

    state = PersonaState(cash_usd=100.0, units=0.0)
    return PersonaDayRecord(
        run_id=uuid4(), population_id="crowd-v2", persona_code=code, symbol="BTCUSDT", simulation_date=DAY, archetype=archetype,
        model="anthropic:claude-haiku-5-5", state_before=state, state_after=state,
        decision=PersonaDecision(action=OrderSide(side), order_source=source, asleep=asleep, trigger="stop_loss" if source == "reflex" else "none"),
        order=PersonaOrder(side=OrderSide(side), price=76_875.0),
    )


def _full_day(**over) -> CrowdRunRecord:
    payload = {**_record().payload,
               "cohort_flows": [{"archetype": "fomo_trader", "n": 9, "buys": 3, "sells": 6, "holds": 0,
                                 "buy_usd": 1_994.0, "sell_usd": 132_150.0, "net_usd": -130_156.0}] * 6,
               "subtype_cohort_flows": [{"subtype": "dca_saver", "n": 2, "buys": 0, "sells": 0, "holds": 2,
                                         "buy_usd": 0.0, "sell_usd": 0.0, "net_usd": 0.0}] * 21,
               "top_posts": [{"code": "FOMO-03", "round": "A", "text": "Cutting <light>."}] * 3,
               "reflex_fills": [{"code": "WHALE-01", "name": "stop_loss", "source": "reflex", "side": "SELL", "usd": -78_672.0}],
               "belief": {"heads_bullish": 3, "heads_bearish": 27, "heads_unclear": 1, "heads_no_read": 7}}
    base = dict(verdict="bearish", flow_ratio=-0.0328, net_flow_usd=-317_571.0, heads_sell=11, heads_hold=23, heads_buy=4,
                heads_asleep=4, n_personas=38, payload=payload)
    base.update(over)
    return _record(**base)


def test_html_leads_with_the_crowd_not_a_signal():
    """The headline is a sentence about people, built from the numbers; the verdict is a strip
    under every person's dot; the money's history and the payoff matrix follow."""
    rec = _full_day()
    payload = rec.payload | {"market": {**rec.payload["market"], "price_change_24h_pct": -3.33}}
    rec = rec.model_copy(update={"payload": payload})
    days = [_day("CAUT-01", "cautious_investor", "HOLD"), _day("CAUT-02", "cautious_investor", "HOLD", asleep=True),
            _day("WHALE-01", "whale_accumulator", "SELL", source="reflex"), _day("FOMO-03", "fomo_trader", "SELL")]
    history = [rec.model_copy(update={"simulation_date": date(2026, 9, d), "verdict": v})
               for d, v in ((16, "bullish"), (17, "neutral"), (18, "bearish"))]
    html = compose_daily_mail(DAY, "BTCUSDT", {"BTCUSDT:crowd": "ok"}, rec, day_records=days, history=history).html
    assert "11 of 38 sold into a 3.3% drop. 4 bought." in html
    assert "19 held, 4 did not look, 1 standing order fired with no one deciding. 27 of the 31 who gave a read called the day bearish." in html
    assert 'title="WHALE-01 · stop loss"' in html and 'title="CAUT-02 · did not look"' in html and "a standing order acted" in html
    assert "WHAT THEIR MONEY SAID" in html and "bearish · net seller -3.28% of equity" in html
    assert "The last 3 closes" in html and "FOMO-03" in html and "Fomo trader" in html
    for section in ("Who moved the money", "If the price moves", "What they said", "ANALYST NOTE · MARKET MAKER", "Details", "WATCH TOMORROW"):
        assert section in html, section


def test_html_is_a_whole_email_document_that_gmail_will_not_clip():
    """A full document with an inbox preview line, well under Gmail's ~102 KB clipping limit on
    a full 38-person day, and a readable alert when no run was stored."""
    rec = _full_day()
    days = [_day(f"FOMO-{i:02d}", "fomo_trader", "SELL") for i in range(38)]
    html = compose_daily_mail(DAY, "BTCUSDT", {"BTCUSDT:crowd": "ok"}, rec, day_records=days, history=[rec] * 14).html
    assert html.startswith("<!doctype html>") and html.endswith("</html>")
    assert "BEARISH · buy/sell/hold 4/11/23" in html.split("</title>")[1][:2000], "the inbox preview line"
    assert "No net flow: dca saver 2" in html and "Cutting &lt;light&gt;." in html
    assert len(html.encode("utf-8")) < 90_000
    no_days = compose_daily_mail(DAY, "BTCUSDT", {"BTCUSDT:crowd": "ok"}, rec).html
    assert "a standing order acted" not in no_days and "closes" not in no_days, "falls back to cohort counts, no strip"
    empty = compose_daily_mail(DAY, "BTCUSDT", {"BTCUSDT:crowd": "failed"}, None).html
    assert "Something failed." in empty and "Who moved the money" not in empty and "✕ crowd failed" in empty
