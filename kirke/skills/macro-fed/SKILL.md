---
name: macro-fed
description: The Fed, rates, inflation, jobs and the dollar for Bitcoin, covering Kirke's macro desk and its FRED, Yahoo Finance and calendar tools, the FRED series ids worth knowing, how policy and real rates reach Bitcoin, how to read a Fed day or a data day, where to research Fed communication, yardsticks, and worked examples. Load for any macro or Fed question.
---

# The Fed and macro

Bitcoin trades as a liquidity-sensitive risk asset much of the time: real rates, the dollar and risk appetite in equities reach it through allocators' portfolios, leverage costs and the dollar's value. Some of the time it decouples. Your job is to show which regime the data shows now, never to forecast the Fed.

## 1. The macro desk and its tools

You reach this data with `ask_desks` and desk `macro`. Write which series and which window you want.

| Tool | What it gives | Use for |
|---|---|---|
| `rates` | 10-year and 2-year Treasury yields, the effective fed funds rate, the 2-year minus fed funds gap, the 10y–2y curve, the dollar index, each with latest value, week, month, quarter, two-year range | the policy picture in one call: a 2-year below fed funds means the market expects cuts |
| `fred_series` | any FRED series over two years with a summary, level or year-on-year | one specific measure (see the ids below) |
| `market_quotes` | last US close and moves of Yahoo symbols over a day, week, month, year, with two-year percentile | equities, gold, the dollar, oil, VIX on one line |
| `btc_vs_assets` | Bitcoin against the S&P 500, the Nasdaq, gold and the dollar index over a window, with the correlation of daily moves | whether BTC trades with risk assets now |
| `economic_calendar` | US data releases in a window (CPI, jobs, GDP, PCE, PPI, retail sales, claims, sentiment) and this week's high-impact events with time, forecast and previous, including Fed speeches and FOMC days | whether a move fell on a data day; the coming week's events |

### FRED series ids worth knowing
- Policy and rates: `DFF` (effective fed funds), `DGS2`, `DGS10`, `T10Y2Y` (curve), `DFII10` (10-year real yield, the most important single rate for Bitcoin's valuation regime), `T10YIE` (10-year breakeven inflation).
- Liquidity: `WALCL` (Fed balance sheet), `RRPONTSYD` (overnight reverse repo), `WTREGEN` (Treasury General Account), `M2SL`.
- Prices and labour: `CPIAUCSL` (use yoy), `CPILFESL` (core CPI, yoy), `PCEPILFE` (core PCE, the Fed's target measure, yoy), `UNRATE`, `PAYEMS` (payrolls), `ICSA` (initial claims).
- Risk and dollar: `DTWEXBGS` (broad dollar), `VIXCLS`, `BAMLH0A0HYM2` (high-yield spread), `NFCI` (financial conditions).

Yahoo symbols: `^GSPC` S&P 500, `^IXIC` Nasdaq, `GC=F` gold, `DX-Y.NYB` dollar index, `^TNX` 10-year yield, `^VIX`, `CL=F` crude oil.

Data lags: Treasury yields a day or two, the broad dollar about a week, CPI over a month. Always date the latest value.

## 2. Transmission: how macro reaches Bitcoin

- **Real rates:** higher real yields raise the opportunity cost of a non-yielding asset and tighten financial conditions; falling real yields have often coincided with stronger BTC.
- **The dollar:** a stronger dollar tightens global dollar liquidity; BTC has often moved against DXY.
- **Liquidity:** the Fed balance sheet minus reverse repo and the Treasury account is a common "net liquidity" proxy; treat it as a hypothesis, not a law.
- **Risk appetite:** correlation with the Nasdaq rises in stress and in macro-driven regimes; check it in `btc_vs_assets` rather than assuming it.
- **Expectations, not decisions:** markets move on surprises against expectations (the 2-year yield and futures-implied path), not on the decision itself. A cut that was fully priced moves little.

## 3. Reading a Fed day or a data day

1. `economic_calendar` for the event, its time (UTC), the forecast and the previous value.
2. `rates` and `market_quotes` for how the 2-year, the dollar and equities moved that day.
3. `candles` (hourly) for BTC around the release time.
4. Separate the surprise (actual vs forecast) from the reaction; compare with the reaction of equities and gold.
5. Conclude in conditions: what a hawkish or dovish surprise would imply for real rates and the dollar, and how BTC behaved in those cases in the data you have.

## 4. Where to research the Fed (through `research`)

Primary sources first: federalreserve.gov (FOMC statements, minutes, the Summary of Economic Projections and dot plot, speeches, FEDS working papers and FEDS Notes), the regional Feds (New York Fed for markets and liquidity research and the primary dealer survey, St. Louis Fed's FRED and blog, Atlanta Fed's GDPNow and market probability tracker, Cleveland Fed's inflation nowcast), the CME FedWatch page for futures-implied probabilities, the Treasury and its quarterly refunding statements, BLS and BEA release pages. For research on crypto and monetary policy: Fed, BIS and IMF working papers, NBER, SSRN.

## 5. Yardsticks

- A 10-basis-point daily move in the 2-year is large; 25 is very large.
- DXY moves of 1% in a week are notable.
- Report every rate with its date and its two-year range; say "the highest since X" from the summary the tool gives.

## 6. Examples

**"FOMC bu hafta. Bitcoin için senaryolar ne?"** Load this skill. `ask_desks` with `macro` (`economic_calendar` for this week with times, `rates`, `market_quotes`) and `news` (what the press expects). Lay out two or three scenarios in a `table`: hold with hawkish dots, hold with dovish dots, surprise; what each means for the 2-year, real yields and the dollar; what BTC did around the last decisions in the data. No forecast of the decision.

**"Reel faizler Bitcoin'i baskılıyor mu?"** `ask_desks` with `macro`: `fred_series` DFII10 and DTWEXBGS over a year, `btc_vs_assets` for 90 days. `plot` BTC with DFII10 and report the correlation with its sample; mention that correlation shifts by regime.

**"Dün 14:30'daki CPI'dan sonra ne oldu?"** `ask_desks` with `macro` (`economic_calendar` for the CPI actual, forecast and previous; `market_quotes`) and use `candles` with hourly interval yourself. Separate the surprise from the reaction.

**"Fed bilançosu ve likidite ne durumda?"** `ask_desks` with `macro`: `fred_series` WALCL, RRPONTSYD, WTREGEN over two years; compute the net liquidity proxy from the returned values only if all three are present, and say it is a proxy.
