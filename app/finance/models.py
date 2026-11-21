"""Money and nothing else: wallets, orders and the market maker's book.

This package knows no person and no coin. ``units`` is however many coins of the
run's symbol a wallet holds; prices and dollars are plain numbers. A model never
returns money here: it returns an ``OrderIntent``, and the ledger fills it.
"""
from __future__ import annotations

from datetime import date
from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field


class OrderSide(str, Enum):
    BUY = "BUY"
    SELL = "SELL"
    HOLD = "HOLD"


class TradingLimits(BaseModel):
    """What one kind of trader may move in a day, and what a price shock forces them to do.

    ``max_buy_pct_cash`` / ``max_sell_pct_holdings`` cap one day's order whatever was
    asked for. ``forced_sell_pct`` and ``chase_pct`` drive the payoff matrix: the share
    of holdings dumped when a shock passes the holder's loss tolerance, and the share
    of cash chased with when a shock runs away from them.
    """

    archetype: str
    max_buy_pct_cash: float = Field(ge=0.0, le=100.0)
    max_sell_pct_holdings: float = Field(ge=0.0, le=100.0)
    forced_sell_pct: float = Field(ge=0.0, le=100.0, default=0.0)
    chase_pct: float = Field(ge=0.0, le=100.0, default=0.0)


class StandingOrder(BaseModel):
    """A stop or a profit target kept running in code.

    ``pct`` is the unrealized P&L level that fires it (negative for a stop, positive
    for a target); ``sell_pct`` is the share of holdings sold when it does. It runs
    before anyone is asked, so a holder who does not look today is still stopped out.
    """

    kind: str = Field(pattern="^(stop|target)$")
    pct: float
    sell_pct: float = Field(gt=0.0, le=100.0, default=100.0)


class WalletState(BaseModel):
    """A wallet plus the behavioural state the ledger derives from it.

    Nullable fields are null when unmeasured: ``avg_entry`` and ``unrealized_pnl_pct``
    are null while the wallet holds nothing.
    """

    cash_usd: float = Field(ge=0.0)
    units: float = Field(ge=0.0)
    avg_entry: Optional[float] = None
    unrealized_pnl_pct: Optional[float] = None
    realized_pnl_usd: float = 0.0
    equity_usd: float = 0.0
    peak_equity_usd: float = 0.0
    drawdown_pct: float = 0.0
    days_in_position: int = 0
    losing_streak: int = 0
    regret_flag: bool = False
    last_sale_price: Optional[float] = None
    last_sale_date: Optional[date] = None
    mood: str = "neutral"
    last_actions: list[str] = Field(default_factory=list)   # newest last, max 3
    journal: list[str] = Field(default_factory=list)        # newest last, max 5
    # New cash that arrived on a schedule, cumulative. Never flow and never P&L: the
    # evaluator subtracts it before scoring a wallet.
    deposits_total_usd: float = Field(ge=0.0, default=0.0)
    # Stops and targets the holder asked for; they override the standing defaults.
    standing_orders: list[StandingOrder] = Field(default_factory=list)
    # Exits that fired and have not re-armed: a stop or target fires once per crossing,
    # never day after day on the coins it left behind.
    disarmed_reflexes: list[str] = Field(default_factory=list)
    # The price of the last dip tranche; the next one waits for a further step under it.
    # Cleared once the price is back over the average entry.
    last_dip_price: Optional[float] = None
    # Quiet days since the last filled order.
    days_since_trade: int = 0


# Where a day's order came from: a judgement, a standing order, a schedule, or nobody looked.
ORDER_SOURCES: tuple[str, ...] = ("decision", "reflex", "schedule", "asleep")


class OrderIntent(BaseModel):
    """What the ledger needs to fill an order: which side, how much, and the journal line."""

    trigger: str = "none"
    action: OrderSide = OrderSide.HOLD
    size_pct: float = Field(ge=0.0, le=100.0, default=0.0)
    confidence: float = Field(ge=0.0, le=1.0, default=0.0)
    journal: str = ""
    order_source: str = "decision"


class Order(BaseModel):
    """The executed order after caps. Signed: positive = the holder bought."""

    side: OrderSide
    usd: float = 0.0      # +bought, -sold (notional at price)
    units: float = 0.0    # +bought, -sold
    price: float
    requested_pct: float = 0.0
    executed_pct: float = 0.0
    capped: bool = False
    fee_usd: float = 0.0


class MarketMakerBook(BaseModel):
    """The computed liquidity provider: it takes the other side of net flow."""

    inventory_units: float = 0.0
    cash_usd: float = 0.0
    equity_usd: float = 0.0
    fee_income_usd: float = 0.0


class ForcedFlow(BaseModel):
    """Payoff matrix cell: what the holders' own rules would force at a price shock."""

    shock_pct: float
    forced_sell_usd: float = 0.0
    forced_buy_usd: float = 0.0
    n_forced_sellers: int = 0
    n_forced_buyers: int = 0


__all__ = [
    "ForcedFlow", "MarketMakerBook", "ORDER_SOURCES", "Order", "OrderIntent", "OrderSide",
    "StandingOrder", "TradingLimits", "WalletState",
]
