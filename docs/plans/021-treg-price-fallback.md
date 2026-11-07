# Plan 021 - Price fallback through Treg, then the two-layer split

**Status:** Phase 1 built 2026-11-07 (branch `feat/treg-price-fallback`); Phase 2 not started.

**Goal:** input = any crypto symbol (`BTCUSDT`, `ETHUSDT`, `STRKUSDT`, ...) and the same
daily output the site shows for BTC today. Phase 1 makes the price input resilient:
Yahoo Finance first (no key), the Treg catalog providers behind it on the one Treg token.
Phase 2 separates a crypto (market) layer from the crowd layer behind a `MarketDay`
contract. The brief lives with the owner; this file records what the code does and
where it departs from the brief.

## Phase 1 - the price chain

```text
yfinance  ->  treg_tiingo  ->  treg_twelvedata
```

`settings.price_provider_order` (env `PRICE_PROVIDER_ORDER`) names the rungs;
`infra/services/providers/factory.py` builds them. An empty `treg_api_key` drops the
Treg rungs with one warning, and Yahoo runs alone. The daily workflow sets the same
three names explicitly (`.github/workflows/daily-crowd.yml`).

| Rung | Module | Treg endpoint | Intervals | Volume | Cost (2026-11-07) |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `yfinance` | `yfinance_provider.py` | - | all | yes | free |
| `treg_tiingo` | `treg_tiingo_provider.py` | `tiingo.crypto.prices` | `1h`, `1d` | base + notional + trades | $0, trial pool 20 calls/team/day on Treg's key |
| `treg_twelvedata` | `treg_twelvedata_provider.py` | `twelvedata.time-series` | `1h`, `1d` | **none** (0.0) | $0, trial pool 20 calls/team/day |

Shared rules in `treg_prices.py`: naive UTC timestamps, the caller's `[start, end)`
window enforced client-side (both providers treat their end date as inclusive), NaN or
non-positive closes rejected, duplicate timestamps collapsed, bars sorted; one retry on
a transport failure or a 5xx; 20 s per call; `X-Treg-Route-Max-Cost: 0.001` on every
price call (`0.001` on the rankings call too). A Treg call that is not OK raises
`ExternalAPIError`, so `FallbackDataProvider` moves on.

**Who served the run.** `PriceAgent.last_provider` holds the serving rung (`cache` when
the window was already stored); `scripts/daily_run.py::run_prices_one` logs it
(`served_by=`) and the `prices` LangSmith span carries `price_provider` and
`price_bars`. `FallbackDataProvider` logs `price_provider_fallback_served` whenever a
rung other than the first answered.

**Spot check.** When a `treg_*` rung served the data, `PriceAgent` compares the last
bar's close with the live CoinGecko price from `crawl4ai.crypto.market.rankings`
($0.00025) and warns above 1 % (`price_spot_check_mismatch`). The check never raises
and never changes the bars. CoinGecko ids for it sit in `treg_prices.COINGECKO_IDS`
until the Phase 2 asset registry.

### Endpoint probe (2026-11-07, one real call each; answers saved under `tests/unit_tests/infra/providers/fixtures/treg/`)

| Endpoint | Params sent | HTTP | Cost | Latency | Shape | BTC / ETH / STRK |
| :--- | :--- | :---: | ---: | ---: | :--- | :--- |
| `tiingo.crypto.prices` | `tickers=btcusd&resampleFreq=1day&startDate&endDate` | 200 | $0 | 1.2 s | `[{ticker, baseCurrency, quoteCurrency, priceData:[{date ISO+00:00, open, high, low, close, volume, volumeNotional, tradesDone}]}]`; several tickers per call | all three (`ethusd,strkusd` in one call) |
| `tiingo.crypto.prices` | `resampleFreq=1hour` | 200 | $0 | 1.0 s | 25 bars for `startDate=11-05&endDate=11-06` (end inclusive at 00:00) | BTC |
| `twelvedata.time-series` | `symbol=BTC/USD&interval=1day&outputsize=5` | 200 | $0 | 0.9 s | `{meta:{symbol, exchange:"Binance", type:"Digital Currency"}, values:[{datetime, open, high, low, close}]}` newest first, strings, **no volume** | all three |
| `twelvedata.time-series` | `interval=1h&start_date&end_date&timezone=UTC` | 200 | $0 | - | 25 bars, `datetime` = `YYYY-MM-DD HH:MM:SS` UTC | BTC, STRK |
| `coingecko.search` | `query=starknet` | **404** | $0 | 0.7 s | `{"detail": "no coingecko credential in this org ... marketplace endpoint"}` | refused |
| `coingecko.coins.ohlc` | `coin_id=bitcoin&vs_currency=usd&days=7` | **404** | $0 | 0.8 s | same refusal | refused |
| `coingecko.coins.market-chart` | `coin_id=bitcoin&vs_currency=usd&days=7` | **404** | $0 | 0.7 s | same refusal; Treg suggests `tiingo.crypto.prices` instead | refused |
| `crawl4ai.crypto.market.rankings` | POST `{"coins":"bitcoin,ethereum,starknet","currency":"usd"}` | 200 | $0.00025 | 1.4 s | `{rows:[{symbol, price, high_24h, low_24h, volume_24h, market_cap, updated}]}`, fresh 60 s | all three |

CoinGecko through Treg needs our own CoinGecko credential; Treg accepts only a paid
(pro) key there, and the team's key is the free demo tier, so the CoinGecko rung is
not built. A catalog search (`/catalog/search?q=crypto ohlcv history`) shows no other
crypto-history provider callable on Treg's own key besides Tiingo and Twelve Data.

### Departures from the brief

- **No `TregCoinGeckoProvider`.** See above. If a paid CoinGecko key is ever
  registered in Treg, the rung can be added behind `treg_coingecko` in the factory.
- **`treg_twelvedata` is in.** Step 4 said to add it only if the probe proved crypto
  series: it did (BTC, ETH, STRK on Binance data), so it is the second fallback. Its
  bars carry `volume = 0.0`, which the day's `DailyPrice.volume` then shows as 0.
- **The serving provider is not in `crowd_run_audits`.** That table is the checklist
  audit (plan 019 stage 0) and a column would need a migration; Phase 1 records the
  provider in the run log and on the `prices` span instead. Phase 2's Alembic 0018 can
  add a column if the API should show it.
- **The agent fetches `1h` bars**, not `1d`: `PriceAgent` aggregates hourly bars into
  the day itself, so the UTC day boundary comes from the hourly timestamps. Both rungs
  support `1h`.
- **Yahoo bars are not re-cleaned.** The integrity rules run inside the Treg rungs
  only, so BTC output through Yahoo is byte-for-byte what it was.

### Verification

- `pytest` (free tier): the whole suite, plus `tests/unit_tests/infra/providers/test_treg_price_providers.py`
  (fixture-based parsers, the retry, the chain with Yahoo down and with Yahoo and
  Tiingo down, the factory with and without a key, the spot check).
- `pytest tests/unit_tests/infra/providers/test_treg_price_providers_live.py --run-net`:
  three live calls through the gateway.
- `run_prices_one` with `YFinanceDataProvider._fetch_sync` forced to raise, against a
  stub store: served by `treg_tiingo`, status `ok` (see the PR).

## Phase 2 - two layers (not started)

Asset registry (`core/market/assets.py`), the `MarketDay` contract, the moves
`ai/btc/news -> ai/market/news`, `ai/btc -> ai/crowd`, `core/btc -> core/crowd` with
deprecation shims, asset-neutral prompts, populations `crowd-v1`/`crowd-v2`, Alembic
0018, neutral API field names with aliases, a per-symbol `daily_run` loop with a
dry-run flag, a golden BTC replay before merge.
