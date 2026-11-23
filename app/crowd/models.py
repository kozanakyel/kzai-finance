"""What one crowd day stores: the run record and its audit. Append-only.

One population, one symbol, one day. The flows, the book and the matrix are computed by
``app/finance``; the people's rows are ``app.people.models.PersonaDayRecord``.
"""
from __future__ import annotations

from datetime import date, datetime
from typing import Optional
from uuid import UUID, uuid4

from pydantic import BaseModel, Field

from app.finance.models import ForcedFlow, MarketMakerBook, OrderSide


class CrowdRunRecord(BaseModel):
    """One crowd run (one population, one symbol, one day). Append-only."""

    run_id: UUID = Field(default_factory=uuid4)
    population_id: str
    symbol: str
    simulation_date: date
    generated_at: datetime = Field(default_factory=datetime.utcnow)
    mode: str = "live"                # "live" | "replay"
    close: float

    n_personas: int = 0
    n_called: int = 0
    n_fallback: int = 0
    n_reflex_orders: int = 0            # orders placed by a reflex or a schedule
    deposits_usd: float = 0.0           # new cash today, disclosed, never counted as flow

    buy_usd: float = 0.0
    sell_usd: float = 0.0
    net_flow_usd: float = 0.0
    gross_flow_usd: float = 0.0
    crowd_equity_usd: float = 0.0
    flow_ratio: float = 0.0            # net_flow_usd / crowd_equity_usd
    activity_ratio: float = 0.0        # gross_flow_usd / crowd_equity_usd

    heads_buy: int = 0
    heads_sell: int = 0
    heads_hold: int = 0
    heads_asleep: int = 0               # held because they did not look (a subset of heads_hold)
    headcount_herding: Optional[float] = None    # (buyers - sellers) / N
    capital_herding: Optional[float] = None      # (buy_usd - sell_usd) / gross
    crowd_implied_move_pct: Optional[float] = None

    verdict: str = "neutral"
    verdict_margin: float = 0.0
    # What the awake people think, beside what their money did. Equity-weighted
    # (bullish − bearish) / equity of everyone with a read; None when nobody gave one.
    # pent_up_buy_usd is the equity of people who read bullish and cannot buy (all-in),
    # pent_up_sell_usd the cash of bears who hold no coins. Reported, never counted as
    # flow: the verdict stays verdict_from_flow.
    belief_balance: Optional[float] = None
    pent_up_buy_usd: Optional[float] = None
    pent_up_sell_usd: Optional[float] = None

    market_maker: MarketMakerBook = Field(default_factory=MarketMakerBook)
    # Kept for the days stored before 2026-11-23 (their anchors hash them); new days are null:
    # KZAI no longer computes a payoff matrix or a trap label.
    forced_flows: Optional[list[ForcedFlow]] = None
    trap_side: Optional[str] = None

    cost_usd: float = 0.0
    warnings: list[str] = Field(default_factory=list)
    payload: dict = Field(default_factory=dict)


class PersonaRuleAudit(BaseModel):
    """One decision checked against the checklist rule table.

    ``rule_*`` is the checklist's answer with every text condition read as false;
    ``alt_*`` is set only when reading the text conditions as true changes it.
    ``match`` is None for a fallback: the model never answered, so there is nothing
    to compare.
    """

    persona_code: str
    archetype: str
    model: str = ""
    is_fallback: bool = False
    order_source: str = "decision"      # a reflex / schedule row has no model answer to compare
    llm_trigger: str = "none"
    llm_action: OrderSide = OrderSide.HOLD
    rule_trigger: str = "none"
    rule_action: OrderSide = OrderSide.HOLD
    alt_trigger: Optional[str] = None
    alt_action: Optional[OrderSide] = None
    match: Optional[bool] = None
    can_buy: bool = False
    can_sell: bool = False


class CrowdRunAudit(BaseModel):
    """How much of one run a fixed rule table reproduces, and who could trade at all.

    Derived and deterministic: recomputing it from the same run gives the same row,
    so unlike ``crowd_runs`` it may be upserted. ``match_share`` is None when no
    decision was evaluated; ``cash_share`` is None when the crowd has no equity.
    """

    run_id: UUID
    population_id: str
    symbol: str
    simulation_date: date
    rule_version: str
    computed_at: datetime = Field(default_factory=datetime.utcnow)
    n_people: int = 0                  # everyone in the run, fallbacks included
    n_evaluated: int = 0
    n_match: int = 0
    match_share: Optional[float] = None
    n_judgement: int = 0
    n_rule_trades: int = 0
    n_llm_trades: int = 0
    n_can_buy: int = 0
    n_can_sell: int = 0
    cash_share: Optional[float] = None
    items: list[PersonaRuleAudit] = Field(default_factory=list)

    def summary(self) -> str:
        """One line for the mail and the API, so both say the same."""
        n = self.n_people
        if self.match_share is None:
            return f"rule check: no decision evaluated · checklist {self.rule_version}"
        cash = f"{self.cash_share:.0%}" if self.cash_share is not None else "n/a"
        return (
            f"rule table reproduces {self.n_match}/{self.n_evaluated} decisions ({self.match_share:.0%}) · "
            f"checklist {self.rule_version} · could buy {self.n_can_buy}/{n} · "
            f"could sell {self.n_can_sell}/{n} · cash {cash} of equity"
        )


__all__ = ["CrowdRunAudit", "CrowdRunRecord", "PersonaRuleAudit"]
