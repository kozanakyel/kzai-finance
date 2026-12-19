---
name: game-theory
description: Strategic interaction in the Bitcoin market as Kirke reads it, covering the players and their payoffs, the games that recur (coordination and runs, wars of attrition, liquidation cascades, the arbitrage game, miners' and issuers' incentives, the crowd's temperaments as strategies), how to test a game-theoretic story with Kirke's data, and worked examples. Load when a question is about who does what because of what others do.
---

# Game theory in the market

Prices come from people responding to each other. Game theory names the players, their strategies and payoffs, and the equilibrium that results; it tells you which shocks move the equilibrium and which do not. It stays with you (no desk does it): the desks supply the evidence for each player's position.

## 1. The players and their payoffs

| Player | Payoff and constraint | Their position in our data |
|---|---|---|
| Long-term holders | wealth in BTC, low turnover, sell into strength to realise gains | `cost_basis` (long-term holder cost), `exchange_flows` |
| Short-term holders | recent buyers near breakeven, loss-averse | `cost_basis` (short-term holder cost, MVRV) |
| Leveraged traders | P&L with margin calls; forced to exit when price moves against them | `funding_rates`, `open_interest`, `long_short`, `liquidations` |
| ETF allocators and their clients | benchmark-relative returns, risk budgets, redemptions | `etf_flows`, `ibit_holdings`, `coinbase_premium` |
| Market makers and arbitrageurs | spread and basis capture; capital and inventory limits | `coinbase_premium`, funding vs spot, `options_put_call` |
| Miners | revenue in BTC against costs in fiat; sell to cover costs | `mining_and_fees` |
| Stablecoin issuers and holders | dollar liquidity entering or leaving | `stablecoin_supply`, `stablecoins_on_ethereum` |
| KZAI's temperaments (simulated) | each temperament's written strategy: cautious, methodical, FOMO, panic, speculator, whale | `ask_kzai`: `flow_by_temperament`, `sell_source`, `crowd_traces` |

## 2. The games that recur

- **Coordination and runs** (Diamond and Dybvig 1983; global games, Morris and Shin 1998): when each holder's best response is to sell if others sell, small news can tip the equilibrium. Stablecoin de-pegs and exchange runs are the crypto cases. Evidence: outflows accelerating, premiums breaking, the narrative of "everyone is leaving".
- **Liquidation cascades** (a run on leverage): a price drop forces liquidations, which push price into the next cluster of liquidation levels. Evidence: liquidations by side, open interest dropping, funding resetting.
- **Wars of attrition and short squeezes:** shorts paying negative funding against holders who will not sell; the side with deeper pockets wins. Evidence: negative funding while price holds or rises, open interest rising.
- **Riding the bubble** (Abreu and Brunnermeier 2003): rational traders know the price is high but cannot coordinate the exit; they stay in until a synchronising event. Evidence: high funding and open interest with stalling price, a salient event (a data day, an expiry).
- **The arbitrage game:** gaps persist when closing them is costly or risky (limits to arbitrage); who would close the Coinbase premium or the ETF discount, at what cost.
- **Miners' and issuers' incentives:** miners sell when revenue falls below costs; ETF issuers compete on fees; their behaviour is predictable from their payoff.
- **Beauty contests** (Keynes; Nagel 1995): traders guess what others will think, not what the asset is worth; narratives and round numbers become focal points (Schelling).
- **The crowd as a game:** KZAI's temperaments are strategies played in one population; which strategy earns more in which regime is an evolutionary question (Brock–Hommes switching), worth asking of the record with `crowd_record` by temperament.

## 3. How to use it

1. Name the players who matter for the question and each one's payoff and constraint.
2. State the equilibrium you think the market is in, and the alternative equilibrium it could tip into.
3. Say which observable would show the tip (the desk and tool) and fetch it.
4. Conclude in conditions: "if open interest keeps rising while funding is negative, the shorts are paying to wait; a move above X forces them to buy."

Never turn the game into a trading call; describe the strategic situation and its tipping points.

## 4. Examples

**"Short'lar mı uzunlar mı sıkışmış durumda?"** `ask_desks` with `derivatives`: funding on three exchanges, open interest, long/short (accounts and top traders), liquidations by side over 14 days. Frame it as a war of attrition; `stats` with funding, open interest change and the liquidation split.

**"ETF'ler satarsa kim alır?"** Players: ETF allocators (redeeming), market makers (inventory), long-term holders (bid at lower prices), leveraged longs (forced sellers). `ask_desks` with `flows` and `bitcoin_chain`. Explain the chain of who absorbs the selling and at which cost-basis levels the absorbers change.

**"KZAI'de hangi mizaç stratejisi bu rejimde kazanıyor?"** `ask_kzai`: `crowd_record` and `flow_by_temperament` over the live window by temperament, with the price regime. Frame it as an evolutionary game (strategy payoffs by regime) and note the sample size.
