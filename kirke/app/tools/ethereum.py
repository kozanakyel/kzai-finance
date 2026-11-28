"""The Ethereum and stablecoin desk's tools. Ethereum matters to a Bitcoin letter three ways: the
dollar stablecoins on it are liquidity that can buy bitcoin, WBTC is bitcoin bridged onto it, and
ETH against BTC shows how much risk the market wants. Each tool files its answer as evidence.
"""
from __future__ import annotations

from pydantic_ai.toolsets import FunctionToolset

from app.sources import ethereum
from app.tools.base import Ctx, filed
from app.tools.bitcoin_chain import windowed


async def stablecoins_on_ethereum(ctx: Ctx, start: str | None = None, end: str | None = None) -> dict:
    """Dollar stablecoins circulating on Ethereum per day (DefiLlama), USD billions: USDT, USDC and
    all dollar stablecoins on the chain. Why it matters to bitcoin: this is dollar liquidity already
    inside crypto; growth means fresh dollars that can buy bitcoin, shrinking means redemptions.
    Returns the latest day, 7, 30 and 90 day changes, yardsticks (including the weekly change of
    USDT plus USDC), the last 14 daily rows and each supply's change over the window.

    Args:
        start: First day to measure, YYYY-MM-DD (your brief's window_start). Empty: the run's window.
        end: Last day to measure, YYYY-MM-DD (your brief's window_end). Empty: the run's window.
    """
    return await filed(ctx, "DefiLlama", lambda: windowed(
        ctx, ethereum.stablecoins_on_ethereum, start, end, levels=("usdt_bn", "usdc_bn", "all_bn")))


async def token_supplies(ctx: Ctx) -> dict:
    """Total supply of the USDT, USDC and WBTC contracts on Ethereum now (Etherscan), and WBTC's
    supply history in BTC with its 7, 30, 90 and 365 day change (CoinMetrics). Why it matters to
    bitcoin: WBTC is bitcoin bridged to Ethereum (a falling supply means holders take their bitcoin
    back); the USDT and USDC contract totals include tokens the issuer has not put into circulation,
    so use stablecoins_on_ethereum for circulating dollars.
    """
    return await filed(ctx, "Etherscan, CoinMetrics", ethereum.token_supplies)


async def ethereum_network(ctx: Ctx) -> dict:
    """ETH's price in USD and in BTC, gas prices in gwei and ETH supply figures (staking rewards,
    burnt fees, withdrawals), as Etherscan reports them now. Why it matters to bitcoin: low gas and a
    falling ETH price in BTC mean little appetite for risk on the second-largest chain.
    """
    return await filed(ctx, "Etherscan", ethereum.ethereum_network)


async def eth_btc(ctx: Ctx, start: str | None = None, end: str | None = None) -> dict:
    """The ETH/BTC ratio: ETH priced in BTC, Binance daily closes. Why it matters to bitcoin: rising
    means money moving out along the risk curve into ether, falling means money retreating toward
    bitcoin. Returns the latest close, its 7, 30, 90 and 365 day change in percent, yardsticks, the
    last 14 closes and the change over the window.

    Args:
        start: First day to measure, YYYY-MM-DD (your brief's window_start). Empty: the run's window.
        end: Last day to measure, YYYY-MM-DD (your brief's window_end). Empty: the run's window.
    """
    return await filed(ctx, "Binance", lambda: windowed(ctx, ethereum.eth_btc, start, end, levels=("value",)))


toolset = FunctionToolset([stablecoins_on_ethereum, token_supplies, ethereum_network, eth_btc])
