"""Scheduled deposits (plan 019 stage 2): new cash arrives, it is disclosed, it is never flow.

A FOMO trader's salary, a parent's monthly transfer, a treasury's budget: real crowds have
money that arrives whether or not the price moved. The deposit is added to cash before the
reflexes run and before the person is asked, so an all-in cohort can act again. It is
recorded on the day (``PersonaDayRecord.deposit_usd``), summed on the run
(``CrowdRunRecord.deposits_usd``) and accumulated in the wallet
(``PersonaState.deposits_total_usd``) so the evaluator can score P&L net of it.
"""
from __future__ import annotations

from datetime import date
from typing import Optional

from core.domain.crowd import PersonaState
from core.domain.persona_home import IncomeSchedule


def income_from_traits(traits: dict) -> Optional[IncomeSchedule]:
    block = traits.get("income")
    return IncomeSchedule.model_validate(block) if block else None


def deposit_for(income: Optional[IncomeSchedule], day: date) -> float:
    """The deposit due on ``day`` under the schedule, or 0.0."""
    if income is None:
        return 0.0
    if income.every == "weekly" and day.weekday() == income.weekday:
        return float(income.usd)
    if income.every == "monthly" and day.day == income.day_of_month:
        return float(income.usd)
    return 0.0


def apply_deposit(state: PersonaState, usd: float, price: float) -> PersonaState:
    """Cash and equity rise by the deposit; the peak rises with it so a deposit never
    reads as a recovery from drawdown, and the running total is kept for the scorer."""
    if usd <= 0:
        return state
    cash = state.cash_usd + usd
    equity = cash + state.btc_units * price
    peak = state.peak_equity_usd + usd
    return state.model_copy(
        update={
            "cash_usd": round(cash, 2),
            "equity_usd": round(equity, 2),
            "peak_equity_usd": round(peak, 2),
            "drawdown_pct": round((equity - peak) / peak * 100, 4) if peak > 0 else 0.0,
            "deposits_total_usd": round(state.deposits_total_usd + usd, 2),
        }
    )


__all__ = ["apply_deposit", "deposit_for", "income_from_traits"]
