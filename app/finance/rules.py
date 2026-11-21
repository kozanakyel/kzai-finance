"""The rules a holder trades by: standing orders, schedules, deposits and the size table.

Each is validated once from the person's ``persona.yaml`` block and evaluated in code
(``reflexes.py``, ``income.py``, ``ledger.py``). An unset rule is ``None``, never a
silently invented default.
"""
from __future__ import annotations

from typing import Literal, Optional

from pydantic import BaseModel, Field, field_validator, model_validator

Conviction = Literal["light", "normal", "heavy"]
CONVICTIONS: tuple[str, ...] = ("light", "normal", "heavy")


class DcaSchedule(BaseModel):
    """Buy on a schedule, whatever the tape says."""

    weekday: int = Field(ge=0, le=6, description="0 = Monday")
    usd: Optional[float] = Field(default=None, gt=0)
    pct_cash: Optional[float] = Field(default=None, gt=0, le=100)

    @model_validator(mode="after")
    def _one_amount(self) -> "DcaSchedule":
        if (self.usd is None) == (self.pct_cash is None):
            raise ValueError("a DCA schedule names exactly one of usd or pct_cash")
        return self


class RebalanceBand(BaseModel):
    """Trade back to a target asset weight once the weight leaves the band."""

    target_asset_weight: float = Field(ge=0.0, le=1.0)
    band: float = Field(gt=0.0, le=0.5)


class DipBuy(BaseModel):
    """Buy a tranche when the price stands ``every_pct`` under the average entry, then again
    each time it falls another ``every_pct`` under the last tranche: buying into fear in steps,
    never all at once. The steps start over once the price is back over the average."""

    every_pct: float = Field(gt=0, le=90)
    buy_pct_cash: float = Field(gt=0, le=100)


class Reflexes(BaseModel):
    """Standing orders evaluated in code before anyone is asked."""

    stop_loss_pct: Optional[float] = Field(default=None, gt=0, description="sell when unrealized P&L <= -x")
    stop_sell_pct: float = Field(default=100.0, gt=0, le=100)
    take_profit_pct: Optional[float] = Field(default=None, gt=0, description="sell when unrealized P&L >= x")
    take_profit_sell_pct: float = Field(default=50.0, gt=0, le=100)
    dca: Optional[DcaSchedule] = None
    rebalance: Optional[RebalanceBand] = None
    dip_buy: Optional[DipBuy] = None

    def is_empty(self) -> bool:
        return (
            self.stop_loss_pct is None and self.take_profit_pct is None
            and self.dca is None and self.rebalance is None and self.dip_buy is None
        )


class IncomeSchedule(BaseModel):
    """New cash on a schedule; disclosed as a deposit, never counted as flow."""

    usd: float = Field(gt=0)
    every: Literal["weekly", "monthly"]
    weekday: Optional[int] = Field(default=None, ge=0, le=6)
    day_of_month: Optional[int] = Field(default=None, ge=1, le=28)

    @model_validator(mode="after")
    def _day_matches_cadence(self) -> "IncomeSchedule":
        if self.every == "weekly" and self.weekday is None:
            raise ValueError("a weekly income names its weekday")
        if self.every == "monthly" and self.day_of_month is None:
            raise ValueError("a monthly income names its day_of_month")
        return self


class Sizes(BaseModel):
    """Conviction -> percent. BUY is % of cash, SELL is % of holdings."""

    buy: dict[str, float]
    sell: dict[str, float]

    @field_validator("buy", "sell")
    @classmethod
    def _three_levels(cls, value: dict[str, float]) -> dict[str, float]:
        if tuple(sorted(value)) != tuple(sorted(CONVICTIONS)):
            raise ValueError(f"sizes need exactly {CONVICTIONS}")
        for k in CONVICTIONS:
            if not 0 < value[k] <= 100:
                raise ValueError(f"size {k} must be in (0, 100]")
        if not value["light"] <= value["normal"] <= value["heavy"]:
            raise ValueError("sizes must not shrink with conviction")
        return value


__all__ = ["CONVICTIONS", "Conviction", "DcaSchedule", "DipBuy", "IncomeSchedule", "RebalanceBand", "Reflexes", "Sizes"]
