"""The chart catalogue's names, what each shows, and which desk's data it draws.

A chart is drawn only by ``draw_chart`` (``app/tools/charts.py``), from the data the run already
fetched, and written straight to R2. Nothing is drawn in advance and nothing is kept on disk.
The ``charts`` skill (``skills/charts/SKILL.md``) describes each kind for the writers in full.
"""
from __future__ import annotations

from typing import Literal

ChartKind = Literal[
    # the crowd: KZAI's simulated crowd
    "price_verdicts", "said_vs_did", "net_flow", "flow_by_temperament", "sell_source", "scorecard", "similar_days",
    # Bitcoin on chain
    "price_vs_cost_basis", "exchange_flows",
    # Ethereum and stablecoins
    "stablecoin_supply", "eth_btc",
    # capital flows
    "etf_flows", "coinbase_premium",
    # derivatives
    "funding_oi", "long_short", "liquidations",
    # macro
    "btc_vs_assets", "rates_dollar",
    # news and mood
    "fear_greed", "search_interest",
    # the two halves side by side
    "crowd_vs_market",
    # the altcoin crowds beside Bitcoin's
    "altcoin_crowds",
]

# kind -> (the desk whose data it draws, what it shows in one line)
CHART_KINDS: dict[str, tuple[str, str]] = {
    "price_verdicts": ("crowd", "BTC close with the crowd's daily verdict marked on each day, replay and live days split"),
    "said_vs_did": ("crowd", "per day: how many read the day bearish (or bullish) against how many actually sold (or bought)"),
    "net_flow": ("crowd", "per day: dollars the crowd bought minus dollars it sold"),
    "flow_by_temperament": ("crowd", "over the window: buying and selling by temperament"),
    "sell_source": ("crowd", "where the selling came from: standing orders (stop-loss, take-profit) against choices"),
    "scorecard": ("crowd", "the crowd's calls over the record: which held and which did not"),
    "similar_days": ("crowd", "days in the record like the focus day, and what price and the crowd did the week after"),
    "price_vs_cost_basis": ("bitcoin_chain", "BTC price against the average cost of all coins and of short-term holders"),
    "exchange_flows": ("bitcoin_chain", "BTC moving onto and off exchanges, and the exchange balance"),
    "stablecoin_supply": ("ethereum", "USDT and USDC supply on Ethereum and its weekly change"),
    "eth_btc": ("ethereum", "the ETH/BTC ratio"),
    "etf_flows": ("flows", "daily net flow of the US spot bitcoin ETFs"),
    "coinbase_premium": ("flows", "Coinbase price over Binance price: US buying pressure"),
    "funding_oi": ("derivatives", "perpetual funding rate and open interest"),
    "long_short": ("derivatives", "share of accounts long, all accounts and the largest accounts"),
    "liquidations": ("derivatives", "forced closes of longs and shorts"),
    "btc_vs_assets": ("macro", "BTC, S&P 500, gold and the dollar, indexed to the same start"),
    "rates_dollar": ("macro", "US 10-year yield and the dollar index"),
    "fear_greed": ("news", "the Fear and Greed index with the price"),
    "search_interest": ("news", "Google search interest in bitcoin"),
    "crowd_vs_market": ("crowd", "the crowd's net flow beside the ETF flow or the price, day by day"),
    "altcoin_crowds": ("crowd", "the Bitcoin, Ethereum and Starknet crowds' verdicts day by day, the days they split marked"),
}
