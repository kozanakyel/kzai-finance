"""Where people meet money: a person's opening wallet, the crowd's payoff matrix, belief vs money.

``app/finance`` never sees a person; this module hands it the numbers it needs.
"""
from __future__ import annotations

from app.finance.ledger import open_wallet
from app.finance.models import ForcedFlow, TradingLimits, WalletState
from app.finance.payoff import DEFAULT_SHOCKS_PCT, Holder
from app.finance.payoff import forced_flows as holder_forced_flows
from app.people.models import Persona
from app.society.aggregate import BeliefRow
from app.society.aggregate import belief_balance as society_belief_balance


def initial_state(persona: Persona, price: float) -> WalletState:
    """The wallet this person wakes up with on their first day of a symbol."""
    return open_wallet(persona.initial_cash_usd, persona.initial_asset_fraction, price)


def forced_flows(
    personas: list[Persona],
    states: list[WalletState],
    limits: dict[str, TradingLimits],
    price: float,
    shocks_pct: tuple[float, ...] = DEFAULT_SHOCKS_PCT,
) -> list[ForcedFlow]:
    """The payoff matrix for these people, each on their own limits and standing rules."""
    holders = [
        Holder(state=state, limits=limits.get(persona.archetype), traits=persona.traits)
        for persona, state in zip(personas, states)
    ]
    return holder_forced_flows(holders, price, shocks_pct)


def belief_balance(rows: list[tuple[str | None, WalletState, bool, bool]]) -> dict:
    """What the awake people think, beside what their money did.

    ``rows`` are ``(read, state_after, can_buy, can_sell)`` per person. Heads are counted
    per read; the balance is equity-weighted (bullish − bearish) over the equity of
    everyone who gave a read, None when nobody did (never 0). Pent-up demand is the
    equity of bulls who cannot buy and the cash of bears who cannot sell: belief the
    ledger could not turn into an order. Nothing here enters the verdict.
    """
    return society_belief_balance(
        [
            BeliefRow(
                read=read,
                weight=state.equity_usd,
                can_act_for=can_buy,
                can_act_against=can_sell,
                blocked_for_amount=state.equity_usd,
                blocked_against_amount=state.cash_usd,
            )
            for read, state, can_buy, can_sell in rows
        ]
    )


__all__ = ["belief_balance", "forced_flows", "initial_state"]
