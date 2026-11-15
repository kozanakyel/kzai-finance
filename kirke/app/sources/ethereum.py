"""Ethereum and stablecoins, read for what they say about Bitcoin: dollar liquidity sitting on
Ethereum (USDT and USDC), bitcoin bridged to Ethereum (WBTC) and risk appetite (ETH against BTC).

Etherscan V2 (ETHERSCAN_API_KEY; the free tier allows three calls a second) gives the live figures,
DefiLlama the daily history of stablecoins on Ethereum, CoinMetrics the history of WBTC's supply and
Binance the ETH/BTC daily candles.
"""
from __future__ import annotations

import asyncio
import time
from datetime import datetime, timezone
from typing import Any

from app.config.settings import settings
from app.evidence.log import Datum
from app.infra import http
from app.sources.bitcoin_chain import (COINMETRICS, HISTORY_DAYS, days_before, pct, span, table, utc_day,
                                       value_on)
from app.sources.cache import DAILY, HOURLY, source
from app.sources.prices import BINANCE_SPOT
from app.sources.series import Series, diff, points, summarize
from app.shared.clock import today
from app.shared.errors import ExternalAPIError, MissingKeyError

ETHERSCAN = "https://api.etherscan.io/v2/api"
TOKENS = {"USDT": ("0xdAC17F958D2ee523a2206206994597C13D831ec7", 6),
          "USDC": ("0xA0b86991c6218b36c1d19D4a2e9Eb0cE3606eB48", 6),
          "WBTC": ("0x2260FAC5E5542a773Aa44fBCfeDf7C193bc2C599", 8)}
LLAMA = "https://stablecoins.llama.fi/stablecoincharts"
LLAMA_COINS = {"USDT": 1, "USDC": 2}           # DefiLlama's stablecoin ids
WEI = 1e18

_SLOTS: dict[str, tuple[asyncio.AbstractEventLoop, asyncio.Semaphore]] = {}


def _slots() -> asyncio.Semaphore:
    loop = asyncio.get_running_loop()
    held = _SLOTS.get("etherscan")
    if held is None or held[0] is not loop:
        held = _SLOTS["etherscan"] = (loop, asyncio.Semaphore(3))
    return held[1]


async def etherscan(params: dict[str, Any]) -> Any:
    """One Etherscan V2 call on Ethereum mainnet. The free tier allows three calls a second, so a
    call holds one of three slots until a second after its answer came back (the server has then
    surely counted it); a call refused for the rate is tried once more."""
    if not settings.etherscan_api_key:
        raise MissingKeyError("ETHERSCAN_API_KEY")
    answer: Any = None
    for attempt in (1, 2):
        async with _slots():
            try:
                answer = await http.get_json(ETHERSCAN, params={"chainid": 1, **params, "apikey": settings.etherscan_api_key})
            finally:
                await asyncio.sleep(1.05)
        if isinstance(answer, dict) and str(answer.get("status")) == "1":
            return answer["result"]
        if attempt == 1 and "rate limit" not in str(answer).lower():
            break
    what = (answer.get("result") or answer.get("message")) if isinstance(answer, dict) else answer
    raise ExternalAPIError(f"Etherscan refused {params.get('module')}.{params.get('action')}: {str(what)[:120]}")


async def llama_stablecoins(chain: str = "all", coin: int | None = None) -> Series:
    """Dollar stablecoins circulating on ``chain`` ("all" for every chain), USD billions per day,
    over the last 800 days; ``coin`` narrows it to one stablecoin (1 USDT, 2 USDC)."""
    rows = await http.get_json(f"{LLAMA}/{chain}", params={"stablecoin": coin} if coin else None, timeout_s=60.0)
    cutoff = days_before(today().isoformat(), HISTORY_DAYS)
    series = [(utc_day(r["date"]), ((r.get("totalCirculatingUSD") or {}).get("peggedUSD") or 0.0) / 1e9)
              for r in rows if r.get("date")]
    series = sorted(p for p in series if p[0] >= cutoff)
    if not series:
        raise ExternalAPIError(f"DefiLlama returned no stablecoin history for {chain}")
    return series


def changes(series: Series, ns: tuple[int, ...] = (7, 30, 90), digits: int = 2) -> dict[str, float | None]:
    """The latest value minus the value ``n`` days before, for each ``n``."""
    d0, v0 = series[-1]
    before = {n: value_on(series, days_before(d0, n)) for n in ns}
    return {f"{n}_days": round(v0 - b, digits) + 0.0 if b is not None else None for n, b in before.items()}


@source(ttl=DAILY)
async def stablecoins_on_ethereum(days: int = 400) -> Datum:
    """USDT, USDC and all dollar stablecoins circulating on Ethereum per day (DefiLlama), in USD
    billions, with their weekly and monthly changes."""
    days = span(days)
    every, usdt, usdc = await asyncio.gather(llama_stablecoins("Ethereum"),
                                             llama_stablecoins("Ethereum", LLAMA_COINS["USDT"]),
                                             llama_stablecoins("Ethereum", LLAMA_COINS["USDC"]))
    usdc_by_day = dict(usdc)
    both = [(d, v + usdc_by_day[d]) for d, v in usdt if d in usdc_by_day]
    week = diff(both, 7)
    d0 = both[-1][0]
    note = ("Dollar stablecoins circulating on Ethereum, USD billions (DefiLlama). This is dollar liquidity already "
            "inside crypto: growth means fresh dollars are arriving and can buy bitcoin; shrinking means dollars are "
            "being redeemed. The latest day is DefiLlama's snapshot so far today.")
    return Datum("DefiLlama stablecoins", "https://defillama.com/stablecoins/Ethereum", {
        "note": note,
        "latest": {"date": d0, "usdt_bn": round(usdt[-1][1], 2), "usdc_bn": round(usdc[-1][1], 2),
                   "usdt_plus_usdc_bn": round(both[-1][1], 2), "all_dollar_stablecoins_bn": round(every[-1][1], 2)},
        "change_bn": {"usdt": changes(usdt), "usdc": changes(usdc), "usdt_plus_usdc": changes(both),
                      "all_dollar_stablecoins": changes(every)},
        "summary": {"usdt_bn": summarize(usdt, 2), "usdc_bn": summarize(usdc, 2),
                    "all_dollar_stablecoins_bn": summarize(every, 2), "usdt_plus_usdc_7d_change_bn": summarize(week, 2)},
        "series": table({"usdt_bn": usdt, "usdc_bn": usdc, "all_bn": every, "usdt_usdc_7d_change_bn": week}, days,
                        dict.fromkeys(("usdt_bn", "usdc_bn", "all_bn", "usdt_usdc_7d_change_bn"), 3))})


async def _wbtc_history() -> Series:
    start = days_before(today().isoformat(), HISTORY_DAYS)
    answer = await http.get_json(COINMETRICS, params={"assets": "wbtc", "metrics": "SplyCur", "frequency": "1d",
                                                      "start_time": start, "page_size": 10000}, timeout_s=60.0)
    series = [(r["time"][:10], float(r["SplyCur"])) for r in answer.get("data") or [] if r.get("SplyCur") not in (None, "")]
    if not series:
        raise ExternalAPIError("CoinMetrics returned no WBTC supply")
    return series


@source(ttl=DAILY)
async def token_supplies() -> Datum:
    """Total supply of USDT, USDC and WBTC on Ethereum now (Etherscan), with WBTC's daily supply
    history (CoinMetrics): WBTC is bitcoin bridged to Ethereum."""
    answers = await asyncio.gather(*[etherscan({"module": "stats", "action": "tokensupply", "contractaddress": address})
                                     for address, _ in TOKENS.values()])
    supply = {name: round(int(raw) / 10 ** decimals, 2) for (name, (_, decimals)), raw in zip(TOKENS.items(), answers)}
    gaps: list[str] = []
    try:
        wbtc = await _wbtc_history()
    except Exception as exc:  # noqa: BLE001 - the live figures stand without the history
        wbtc, gaps = [], [f"WBTC supply history unavailable: {exc}"]
    note = ("Total supply of each token contract on Ethereum mainnet, read now. For USDT and USDC this counts tokens the "
            "issuer holds but has not put into circulation, so it is higher than DefiLlama's circulating figure. WBTC "
            "is bitcoin held by a custodian and issued as a token on Ethereum: its supply is bitcoin bridged to Ethereum, "
            "and a falling supply means holders are taking their bitcoin back.")
    data: dict[str, Any] = {"note": note, "as_of": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
                            "total_supply": supply, "contracts": {name: address for name, (address, _) in TOKENS.items()},
                            "gaps": gaps}
    if wbtc:
        data["wbtc_supply_btc"] = {"date": wbtc[-1][0], "value": round(wbtc[-1][1], 2),
                                   "change_btc": changes(wbtc, (7, 30, 90, 365)), "summary": summarize(wbtc, 2)}
        data["series"] = points(wbtc[-span(400):], 2)
    return Datum("Etherscan (token supply), CoinMetrics community API (WBTC history)",
                 f"https://etherscan.io/token/{TOKENS['WBTC'][0]}", data)


@source(ttl=HOURLY)
async def ethereum_network() -> Datum:
    """ETH's price in USD and BTC, gas prices and ETH supply figures, as Etherscan reports them now."""
    supply, gas, price = await asyncio.gather(etherscan({"module": "stats", "action": "ethsupply2"}),
                                              etherscan({"module": "gastracker", "action": "gasoracle"}),
                                              etherscan({"module": "stats", "action": "ethprice"}))
    note = ("Gas in gwei: what a transaction pays per unit of gas; low gas means little demand for block space. Supply "
            "figures are Etherscan's own, in ETH: the supply it reports, staking rewards paid by the beacon chain, fees "
            "burnt since EIP-1559 and ETH withdrawn from staking.")
    priced = datetime.fromtimestamp(int(price["ethusd_timestamp"]), tz=timezone.utc)
    return Datum("Etherscan", "https://etherscan.io/gastracker", {
        "note": note,
        "eth_price": {"usd": float(price["ethusd"]), "btc": float(price["ethbtc"]), "time": priced.strftime("%Y-%m-%d %H:%M UTC")},
        "gas_gwei": {"safe": round(float(gas["SafeGasPrice"]), 3), "standard": round(float(gas["ProposeGasPrice"]), 3),
                     "fast": round(float(gas["FastGasPrice"]), 3), "base_fee": round(float(gas["suggestBaseFee"]), 3),
                     "block": int(gas["LastBlock"])},
        "supply_eth": {"eth_supply": round(int(supply["EthSupply"]) / WEI),
                       "staking_rewards": round(int(supply["Eth2Staking"]) / WEI),
                       "burnt_fees": round(int(supply["BurntFees"]) / WEI),
                       "withdrawn_from_staking": round(int(supply["WithdrawnTotal"]) / WEI)}})


@source(ttl=DAILY)
async def eth_btc(days: int = 400) -> Datum:
    """ETH priced in BTC: Binance daily closes (UTC), complete days only."""
    days = span(days)
    rows = await http.get_json(f"{BINANCE_SPOT}/klines", params={"symbol": "ETHBTC", "interval": "1d", "limit": 1000})
    now_ms = time.time() * 1000
    series = [(utc_day(r[0]), float(r[4])) for r in rows if int(r[6]) < now_ms]
    if not series:
        raise ExternalAPIError("Binance returned no ETHBTC candles")
    d0, v0 = series[-1]
    note = ("ETH priced in BTC. Rising: money is moving out along the risk curve, from bitcoin into ether; falling: "
            "money is retreating toward bitcoin, usually a sign of caution.")
    return Datum("Binance", "https://www.binance.com/en/trade/ETH_BTC", {
        "note": note, "latest": {"date": d0, "eth_btc": round(v0, 6)},
        "change_pct": {f"{n}_days": pct(v0, value_on(series, days_before(d0, n))) for n in (7, 30, 90, 365)},
        "summary": summarize(series, 5), "series": points(series[-days:], 6)})
