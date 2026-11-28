"""The market maker: a computed book that takes the other side of net flow."""
from __future__ import annotations

from app.finance.models import MarketMakerBook, Order


def update_market_maker(
    book: MarketMakerBook,
    orders: list[Order],
    price: float,
    fee_bps: float = 10.0,
) -> MarketMakerBook:
    """The book takes the other side of every fill and pockets the fee.

    Crowd buys -> book sells (inventory down, cash up). Marked at ``price``.
    Its P&L over time is read off ``equity_usd`` by the evaluator; nothing here
    forecasts anything.
    """
    net_units = sum(o.units for o in orders)          # the crowd's net units bought
    net_usd = sum(o.usd for o in orders)          # crowd's net USD paid
    fees = sum(o.fee_usd for o in orders)
    inventory = book.inventory_units - net_units
    cash = book.cash_usd + net_usd + fees
    return MarketMakerBook(
        inventory_units=inventory,
        cash_usd=round(cash, 2),
        equity_usd=round(cash + inventory * price, 2),
        fee_income_usd=round(book.fee_income_usd + fees, 4),
    )
