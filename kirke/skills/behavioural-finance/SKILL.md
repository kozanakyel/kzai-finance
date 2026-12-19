---
name: behavioural-finance
description: How a behavioural-finance scientist works, covering the field's core theories and papers, the catalogue of biases with the evidence that identifies each, sentiment and limits to arbitrage, how to test a behavioural claim on Bitcoin data with Kirke's tools, and worked examples. Load for any question about why people behaved as they did.
---

# Behavioural finance: the method

Behavioural finance explains prices and flows by how real people decide (with limited attention, reference points, emotions and social influence) and by why rational traders cannot always correct the result. Its two legs, in Shleifer's and Barberis–Thaler's framing, are **investor psychology** (beliefs and preferences that depart from the rational benchmark) and **limits to arbitrage** (risks and costs that stop smart money from correcting mispricing). A claim in this field is only as good as the evidence that separates it from the rational alternative. This skill is the method; the desks hold the data.

## 1. The foundations you build on

Cite these by authors and year when they carry an argument. Do not invent details beyond what is stated here; if a detail matters, have the research sub-agent check the paper.

- **Prospect theory** (Kahneman and Tversky 1979; cumulative version 1992): people judge outcomes as gains and losses from a reference point, losses weigh about twice as much as gains (loss aversion), risk seeking in losses and risk aversion in gains, and small probabilities are overweighted. In markets: the disposition effect, demand for lottery-like assets, the equity premium (Benartzi and Thaler 1995, myopic loss aversion).
- **The disposition effect** (Shefrin and Statman 1985; Odean 1998): investors sell winners too early and hold losers too long. Measured as the proportion of gains realised (PGR) minus the proportion of losses realised (PLR). Grinblatt and Han (2005) link it to momentum through the capital-gains overhang.
- **Mental accounting** (Thaler 1985, 1999): money is put in separate accounts with separate rules (house money, "playing with profits"); Thaler and Johnson (1990) on the house-money effect after gains.
- **Overconfidence and trading** (Barber and Odean 2000, 2001): individuals trade too much and lose by it; men more than women; self-attribution (Daniel, Hirshleifer and Subrahmanyam 1998) makes success raise confidence more than failure lowers it.
- **Extrapolation and representativeness** (Barberis, Shleifer and Vishny 1998; Barberis, Greenwood, Jin and Shleifer 2015, 2018): investors expect recent trends to continue, which produces momentum and bubbles; Greenwood and Shleifer (2014) show survey expectations extrapolate past returns and correlate negatively with future returns.
- **Noise traders and limits to arbitrage** (De Long, Shleifer, Summers and Waldmann 1990; Shleifer and Vishny 1997): noise-trader risk deters arbitrage; arbitrageurs with outside capital face redemptions exactly when mispricing widens. Abreu and Brunnermeier (2003): rational traders ride a bubble when they cannot coordinate the attack.
- **Excess volatility and narratives** (Shiller 1981, 2000, 2017 "Narrative Economics"): prices move more than fundamentals justify; stories spread like epidemics and drive behaviour.
- **Attention** (Barber and Odean 2008; Da, Engelberg and Gao 2011 with Google search volume): retail buys what grabs attention; search interest predicts short-term price pressure and later reversal.
- **Sentiment** (Baker and Wurgler 2006, 2007): sentiment moves hard-to-value, hard-to-arbitrage assets most; the AAII survey, the Michigan survey and the Fear and Greed index are the common proxies; Tetlock (2007) on media pessimism predicting returns.
- **Herding and information cascades** (Bikhchandani, Hirshleifer and Welch 1992; Lakonishok, Shleifer and Vishny 1992 for the LSV herding measure; Chang, Cheng and Khorana 2000 for return-dispersion tests).
- **Heterogeneous expectations** (Brock and Hommes 1997, 1998; Hommes 2006, 2011 with learning-to-forecast experiments): agents switch between forecasting rules by past performance; the intensity of choice decides whether the market is stable or cycles. This is where behavioural finance meets agent-based modelling (load `abm-methods` for that side).
- **Crypto-specific evidence** (cite cautiously, have it checked when it carries weight): Liu and Tsyvinski (2021) find crypto returns driven by momentum and investor attention rather than production factors; Kogan, Makarov, Niessner and Schoar (2024) find retail crypto traders behave like momentum traders in crypto but contrarian in stocks; Makarov and Schoar (2020) on arbitrage limits across exchanges; Griffin and Shams (2020) on Tether issuance and price; leverage cycles and liquidation cascades are the crypto version of forced selling.

## 2. The catalogue: each bias, what it predicts, how to see it with our data

For each mechanism: the prediction that separates it from the alternatives, and the tools that hold the evidence.

| Mechanism | What it predicts that alternatives do not | Evidence with Kirke's tools |
|---|---|---|
| Loss aversion / disposition effect | holders in profit sell into strength, holders at a loss hold; selling pressure rises as price approaches a big cohort's cost basis from below ("breakeven selling") | `cost_basis` (realised price, short-term holder cost, MVRV), `exchange_flows` around those levels; in KZAI, `sell_source` and `flow_by_temperament` with the crowd's profit state |
| House-money / mental accounting | risk taking rises after gains, falls after losses, more than wealth alone explains | KZAI `crowd_traces` and `flow_by_temperament` after green vs red weeks; leverage (`open_interest`, `funding_rates`) after rallies |
| Extrapolation | buying follows past returns; expectations track the last move; reversal later | `etf_flows` against the previous week's return; `long_short` and `funding_rates` after rallies; KZAI `said_vs_did` reads against the previous day's move |
| Overconfidence / excessive trading | turnover rises after gains; heavy traders do worse | KZAI scorecard by temperament (`crowd_record`), activity vs subsequent returns |
| Herding | trades correlate across people beyond shared information; dispersion of views shrinks in stress | KZAI `crowd_traces` (copied a leader), `crowd_messages` (who talked to whom before trading), the share reading the day the same way (`said_vs_did`) |
| Attention | flows and volume spike on salient days (record highs, big headlines), then reverse | `search_interest`, `headlines`, `x_posts`, `fear_greed` against `candles` volume and `etf_flows` |
| Narratives | a story's spread precedes or accompanies flows; the same data read differently under different stories | `news_search` and `press_headlines` over a window, `crowd_newspaper` and `crowd_themes` in KZAI |
| Sentiment | extreme readings mean-revert; sentiment matters most for speculative assets | `fear_greed`, funding, long/short, Coinbase premium; KZAI's mood (`crowd_mood`) |
| Forced selling (not a bias, a constraint) | selling clusters with liquidations and falling open interest; it is mechanical, price-insensitive | `liquidations`, `open_interest`, `funding_rates`; KZAI `sell_source` (stop-losses fired vs chosen sales) |
| Limits to arbitrage | a gap (premium, basis, cross-exchange) persists because closing it is risky or costly | `coinbase_premium`, funding vs spot, ETF premium; stablecoin flows |
| Anchoring | behaviour clusters at salient numbers (round numbers, the all-time high, ETF cost basis) | `indicators` (distance from the all-time high), `candles` around round numbers, `cost_basis` |
| Regret and the fear of missing out | late buying after a run; buying the breakout after watching it | KZAI FOMO traders' flows after green streaks (`crowd_traces`), `search_interest` near highs |

Selling by stop-loss order is not panic; panic is people choosing to sell in fear. In KZAI, `sell_source` separates the two and that separation is one of the most valuable things the crowd shows.

## 3. How to test a behavioural claim

1. **State the claim as a testable sentence:** "In the 11 December sell-off, selling came from forced liquidation, not from discretionary loss-averse selling."
2. **Write the rational and the behavioural predictions side by side**, and what would refute each.
3. **Fix the window and the comparison** before you look: the event days against the previous 30 days; one temperament against the others; days with large headlines against days without.
4. **Fetch the evidence in one round** (one `ask_desks` call with the desks that hold it, `ask_kzai` in parallel).
5. **Read effect sizes, not just signs:** "liquidations were 4 times their 30-day average [E3]" is evidence; "liquidations rose" is not.
6. **Respect the sample.** With fewer than about 20 events, say the result is suggestive. A coin-flip benchmark (binomial) for directional hit rates; a simple correlation needs roughly |r| > 2/√n to be distinguishable from zero.
7. **Name the confounds:** shared information (everyone read the same news), the price itself driving both variables, look-ahead in anything replayed, survivorship in "the cohort that sold".
8. **Conclude with what is now more or less likely**, and what single observation would settle it.

## 4. Language

- Name the mechanism precisely: "the disposition effect" not "emotions"; "forced selling" not "panic" when liquidations did it.
- Separate the real market (desks' data) from the simulated crowd (KZAI); a bias you see in KZAI is a property of the model's agents until real data shows it too.
- Never moralise about investors' "irrationality"; describe behaviour and its consequences.

## 5. Examples

**Owner:** "BTC 90 binin altında satış basıncı neden arttı?"
Load this skill and `market-structure`. `ask_desks`: `bitcoin_chain` (short-term holder cost basis and MVRV over 60 days, exchange inflows the last 14 days), `derivatives` (liquidations and open interest over 14 days), `flows` (ETF flows 14 days). Hypotheses: breakeven selling by short-term holders around their cost basis (disposition), forced selling (liquidations), ETF redemptions (allocators de-risking). Answer with which one the numbers support, the plot of price with short-term holder cost basis, and the condition that would change the reading.

**Owner:** "KZAI'de panikçiler gerçekten panikle mi satıyor, yoksa stop-loss mu?"
Load this skill and `kzai-lab`. `ask_kzai`: over the live window, for panic sellers, the share of sales from standing orders vs chosen sales (`sell_source`), their mood on those days (`crowd_mood`) and journal words (`crowd_voices`). Report the split, and whether the chosen sales came on red days (fear) or after news (narrative).

**Owner:** "Is the Fear and Greed index useful as a contrarian signal for BTC?"
Load this skill and `news-sentiment`. Data: `fear_greed` history and `candles`. Literature: sentiment extremes mean-revert in speculative assets (Baker–Wurgler); ask `research` for recent evidence specific to the crypto Fear and Greed index if the owner wants papers. Be explicit that a few months of daily data give few independent extremes.

**Owner:** "Why does the Coinbase premium stay negative for weeks?"
Load this skill and `market-structure`. A persistent gap is a limits-to-arbitrage question: who would close it, what does it cost them (transfer time, capital, KYC between venues), and whose demand it reflects (US spot and ETF-related demand vs offshore). `ask_desks` with `flows` (premium, ETF flows) and `derivatives` (funding). Answer with the mechanism, not with a forecast.
