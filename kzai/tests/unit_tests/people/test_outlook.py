"""People look at tomorrow: the outlook answer, its read, and the call scored the next day — free tier."""
from __future__ import annotations

from datetime import date, timedelta
from uuid import uuid4

import pytest
from app.finance.models import Order, OrderSide, WalletState
from app.infra.db.mappers import crowd_mapper
from app.infra.db.models import PersonaDayORM
from app.people.experience import experience_facts
from app.people.homes import TASKS, load_common, load_task
from app.people.models import PersonaDayRecord, PersonaDecision
from app.people.outlook import NO_VIEW, came_true, last_outlook_block
from app.people.validator import validate_decision

from tests.unit_tests.people.test_decision_validator import PAYLOAD, _answer

pytestmark = pytest.mark.free
D0 = date(2026, 11, 16)


def _day(i: int, close: float, said: str | None, plan: str = "") -> PersonaDayRecord:
    state = WalletState(cash_usd=1000.0, units=0.0, equity_usd=1000.0)
    return PersonaDayRecord(
        run_id=uuid4(), population_id="t", persona_code="FOMO-03", symbol="BTCUSDT", simulation_date=D0 + timedelta(days=i),
        archetype="fomo_trader", model="m", state_before=state, state_after=state,
        decision=PersonaDecision(action=OrderSide.HOLD, outlook_tomorrow=said, read_note="the feed is green" if said else "",
                                 plan=plan),
        order=Order(side=OrderSide.HOLD, price=close),
    )


def test_an_answer_about_tomorrow_sets_the_outlook_and_the_read_follows_it() -> None:
    answer = _answer(read=None, read_note=None, outlook={"tomorrow": "up", "this_week": "down", "because": "The filing is priced in.",
                                                        "would_change_my_mind": "A second suit."},
                     plan="If it bounces past the week's high I buy a light one.")
    d = validate_decision(answer, PAYLOAD, PAYLOAD["me"]["sizes"]).decision
    assert (d.outlook_tomorrow, d.outlook_week, d.read) == ("up", "down", "bullish")
    assert d.read_note == "The filing is priced in." and d.outlook_change == "A second suit."
    assert d.plan.startswith("If it bounces") and d.prompt_version == "019"


def test_flat_unsure_no_view_and_no_answer_are_stored_apart() -> None:
    def stored(**outlook) -> dict:
        d = validate_decision(_answer(read=None, outlook={"this_week": "up", **outlook}), PAYLOAD, PAYLOAD["me"]["sizes"])
        assert d.ok, d.errors
        record = _day(0, 60_000.0, None).model_copy(update={"decision": d.decision})
        return crowd_mapper.persona_day_domain_to_orm_dict(record)

    rows = [stored(tomorrow="flat"), stored(tomorrow="unsure"), stored(tomorrow="not_my_horizon"), stored(), stored(tomorrow="moon")]
    assert [r["outlook_tomorrow"] for r in rows] == ["flat", "unsure", NO_VIEW, None, None]
    assert [r["read"] for r in rows] == ["unclear", "unclear", None, None, None]
    assert all(r["outlook_week"] == "up" and r["conviction"] == "normal" for r in rows)
    assert len(NO_VIEW) <= PersonaDayORM.__table__.c.outlook_tomorrow.type.length


def test_no_view_is_an_answer_about_tomorrow_only_and_an_old_shape_answer_still_reads() -> None:
    week = validate_decision(_answer(outlook={"tomorrow": "up", "this_week": NO_VIEW}), PAYLOAD, PAYLOAD["me"]["sizes"])
    assert week.decision.outlook_week is None
    old = validate_decision(_answer(), PAYLOAD, PAYLOAD["me"]["sizes"]).decision
    assert old.read == "bearish" and old.outlook_tomorrow is None


def test_a_call_comes_true_by_the_next_close() -> None:
    assert came_true("up", 0.5) and not came_true("up", 0.49)
    assert came_true("down", -1.2) and not came_true("down", 0.1)
    assert came_true("flat", 0.3) and not came_true("flat", -0.8)
    assert came_true("unsure", 3.0) is None and came_true(NO_VIEW, 3.0) is None and came_true(None, 3.0) is None


def test_my_last_outlook_says_what_i_said_and_what_happened() -> None:
    days = [_day(0, 60_000.0, "down"), _day(1, 61_000.0, None), _day(2, 62_000.0, "up", plan="add on a dip")]
    block = last_outlook_block(days, 61_380.0)
    assert block["date"] == "2026-11-18" and block["i_said_tomorrow"] == "up" and block["my_plan"] == "add on a dip"
    assert block["move_since_pct"] == -1.0 and "came_true" not in block
    assert last_outlook_block([_day(0, 60_000.0, None)], 1.0) is None, "no call yet, no block"


def test_nobody_is_shown_a_score_of_their_calls() -> None:
    days = [_day(0, 60_000.0, "up"), _day(1, 61_000.0, "down"), _day(2, 62_000.0, "flat")]
    told = " ".join(experience_facts(days, D0 + timedelta(days=5))) + str(last_outlook_block(days, 61_000.0))
    assert "true" not in told.lower() and "calls" not in told
    texts = load_common() + "".join(load_task(name) for name in TASKS)
    for gone in ("came true", "were right or wrong", "calls for the"):
        assert gone not in texts, gone


def test_the_decide_message_carries_my_last_outlook_before_the_wallet() -> None:
    from app.people.decide_prompt import DECIDE_INPUT_BLOCKS

    assert DECIDE_INPUT_BLOCKS.index("my_last_outlook") == DECIDE_INPUT_BLOCKS.index("wallet") - 1
