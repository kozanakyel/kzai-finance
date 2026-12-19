---
name: market-structure
description: Reading Bitcoin's market structure with Kirke's desks, covering on-chain holders and cost basis, exchange and ETF flows, stablecoins, the Coinbase premium, leverage and derivatives, Ethereum liquidity, which desk and tool answers what, how each measure maps to a behavioural mechanism, yardsticks, and worked examples. Load for questions about who holds, who flows, and who is levered.
---

# Market structure

Price is the last thing to move. Before it, holders decide whether to sell at a gain or a loss (on-chain cost basis), allocators decide whether to add or redeem (ETF and stablecoin flows), and leveraged traders decide how much risk to carry (funding, open interest, liquidations). Four desks hold this data. Each answers a brief you write; at most three desks in one `ask_desks` call.

## 1. Which desk, which tool

### bitcoin_chain desk
| Tool | What it gives | Behavioural reading |
|---|---|---|
| `cost_basis` | realised price (average cost of all coins), MVRV (price over realised price), short- and long-term holder cost | where holders sit in gain or loss: the disposition effect and breakeven selling cluster around these levels |
| `exchange_flows` | BTC moving onto and off exchanges per day, exchange balances | inflows precede selling intent; outflows suggest holding |
| `network_activity` | active addresses, transactions, transfer volume | attention and use; slow-moving |
| `mining_and_fees` | hash rate (read the 7-day average), fees, miner revenue | miners as forced sellers when revenue falls |

### flows desk
| Tool | What it gives | Behavioural reading |
|---|---|---|
| `etf_flows` | net flow of all US spot ETFs per trading day, BTC and USD | allocators' demand; extrapolation shows as flows chasing last week's return |
| `ibit_holdings` | BlackRock IBIT's bitcoin and net assets | the largest single channel of US demand |
| `coinbase_premium` | Coinbase BTC-USD over Binance BTC-USDT | US spot demand vs offshore; a persistent gap is a limits-to-arbitrage question |
| `stablecoin_supply` | dollar stablecoins on all chains per day | dry powder entering or leaving crypto |

### derivatives desk
| Tool | What it gives | Behavioural reading |
|---|---|---|
| `funding_rates` | perpetual funding on Binance, Bybit, OKX | the price of leverage; high positive funding is crowded longs |
| `open_interest` | Binance BTCUSDT open interest, BTC and USD | how much leverage is in the market |
| `long_short` | share of accounts long (a head count) and top traders | positioning of retail vs larger accounts |
| `options_put_call` | OKX put/call ratio of open interest | demand for protection |
| `liquidations` | forced closes of longs and shorts per day | forced selling or buying, price-insensitive |

### ethereum desk
| Tool | What it gives | Behavioural reading |
|---|---|---|
| `stablecoins_on_ethereum` | USDT, USDC and others on Ethereum | on-chain dollar liquidity |
| `token_supplies` | USDT, USDC, WBTC supply now | bitcoin used as collateral on Ethereum |
| `ethereum_network` | ETH price in USD and BTC, gas, supply | risk appetite in the second asset |
| `eth_btc` | the ETH/BTC ratio | rotation and appetite for riskier crypto |

All desks also have `price_now`, `candles` and `indicators`.

## 2. Yardsticks

- Compare every flow to its own recent history (30-day average, the largest day of the month), not in absolute dollars.
- Funding: positive and rising is crowded long; near zero is balanced; negative while price rises is a short squeeze setup. Report the three exchanges' range.
- Open interest falling with price and high liquidations means deleveraging (forced selling), not discretionary selling.
- MVRV near 1 means the average holder is at breakeven; short-term holder MVRV below 1 means recent buyers are at a loss.
- ETF flows lag price by a day in reporting; always date them by trading day.

## 3. Mechanism map

| You suspect | Look for together |
|---|---|
| Forced selling (a liquidation cascade) | liquidations spike, open interest falls, funding resets toward zero, price gap down |
| Breakeven selling (disposition) | price near short-term holder cost from below, exchange inflows up, no liquidation spike |
| Allocator de-risking | ETF outflows over several days, Coinbase premium negative, equities also down (load `macro-fed`) |
| Crowded longs about to unwind | funding high for days, open interest at a high, long/short heavily long, price stalling |
| Fresh demand | ETF inflows, positive Coinbase premium, stablecoin supply rising, funding moderate |

## 4. Examples

**"Bu düşüş kaldıraç temizliği mi, gerçek satış mı?"** `ask_desks`: `derivatives` (liquidations by side, open interest and funding over the last 10 days), `flows` (ETF flows and Coinbase premium, same window), `bitcoin_chain` (exchange inflows, short-term holder cost). Read with the mechanism map; `plot` price, open interest and liquidations.

**"ETF'lerden çıkış var mı, ne kadar büyük?"** `ask_desks` with `flows`: daily ETF flows for 30 days, the largest outflow day, IBIT's holdings change. Put the 30-day bars on the board and compare the latest days with the month's range.

**"Kısa vadeli yatırımcılar zararda mı?"** `ask_desks` with `bitcoin_chain`: short-term holder cost basis and MVRV, the price's distance from it, exchange inflows. Explain what the disposition effect predicts at that level.

**"Stablecoin arzı artıyor mu?"** `ask_desks` with `flows` (all chains) and `ethereum` (Ethereum share): 90-day change and trend; read it as liquidity, not as a signal.
