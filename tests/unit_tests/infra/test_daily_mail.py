"""The daily result email: send policy, subject shapes, escaping. Free: no network."""
from __future__ import annotations

from datetime import date, datetime

import pytest

from core.domain.crowd import CrowdRunRecord, ForcedFlow, MarketMakerBook
from infra.services.daily_mail import compose_daily_mail, send_daily_mail, should_send

pytestmark = pytest.mark.free

DAY = date(2026, 9, 18)


def _record(**over) -> CrowdRunRecord:
    base = dict(
        population_id="btc-v1", symbol="BTCUSDT", simulation_date=DAY, generated_at=datetime(2026, 9, 18, 15, 5),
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
