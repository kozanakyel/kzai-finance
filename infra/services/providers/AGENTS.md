# infra/services/providers — Price Data Provider Layer

## Purpose
Implements `IFinancialDataProvider` (defined in `core/interfaces/financial_data_provider.py`): resilient, multi-source OHLCV acquisition with automatic fallback (yfinance → Binance → CCXT by default, ordered by `settings.price_provider_order`). The `FallbackDataProvider` tries providers in order and raises `ExternalAPIError` only when all fail.

**yfinance leads by default** — it needs no API key and its stylized facts track Binance to ~1.7% (table below). Binance stays in the chain as the second source.

## Interface Contract
- **All providers accept Binance-format symbols** (e.g. `"BTCUSDT"`) and convert internally via `normalize_symbol()`. Callers never handle provider-specific symbol formats.
- **Output is always `list[OHLCVBar]`.** `buy_sell_ratio` is a `float` only for Binance (which exposes the taker split); it is `None` for yfinance/CCXT. `PriceAgent` treats `None` as neutral (`1.0`).
- Symbol-mapping tables (`binance_to_yahoo`, `binance_to_ccxt`) live in `core/interfaces/financial_data_provider.py` — read them there, don't duplicate the mappings.

## Key-free profile (no Binance credentials)

Every provider except Binance works without an API key. `create_price_provider()` accepts
`ccxt_<exchange>` names, so a fully key-free chain is a config change only:

```bash
PRICE_PROVIDER_ORDER=yfinance,ccxt_kraken
```

Measured on BTCUSDT over 400 daily bars (2026-07-19) — the stylized facts that
`core/analytics` computes are effectively provider-independent:

| Provider | API key | daily σ | excess kurtosis | \|r\| ACF(1) | `buy_sell_ratio` |
| :-- | :-- | --: | --: | --: | :-- |
| `binance` | required | 2.205 % | 7.00 | 0.205 | 0.512 |
| `ccxt_binance` | no | 2.208 % | 6.97 | 0.204 | `None` |
| `ccxt_kraken` | no | 2.209 % | 6.95 | 0.204 | `None` |
| `yfinance` | no | 2.215 % | 7.18 | — | `None` |

Provider-induced spread is ~1.7 % on kurtosis and ~1.5 % on ACF. **The only feature
actually lost without Binance is the taker buy/sell split.** `PriceAgent` writes
`buy_sell_ratio=1.0` when the split is missing while Binance writes ~0.5, so a
`daily_prices` table populated from mixed providers carries an inconsistent scale on
that one column.

**That column is therefore no longer an XGBoost input.** With yfinance leading, keeping
it would have trained the model on provider identity rather than on market behaviour.
`buy_sell_ratio` is still fetched, still stored on `DailyPrice`/`DailyFeatures`, and
still rendered in the reports — it is simply absent from `ModelTrainer.FEATURE_NAMES`.
Historical `daily_prices` rows were left exactly as recorded; the mixed scale lives on
in storage and is harmless there. Every remaining feature means the same thing whichever
provider supplied the bar.

## Rules
1. **Only `core/` dependencies.** Never import from `ai/` or from other `infra/services/` modules.
2. **`normalize_symbol()` must be idempotent** — calling it twice yields the same result.
3. **`get_ohlcv()` is always async.** Wrap sync clients (Binance, CCXT) in `asyncio.to_thread()`.
4. **Return an empty list, don't raise, on no-data** — the fallback provider then tries the next source.
5. **Set `OHLCVBar.provider`** to the provider's name string (`"binance"`, `"yfinance"`, `"ccxt"`).
6. **Third-party kwargs need a contract test.** `yfinance_provider` once passed a kwarg that
   did not exist (`multi_level_column`), so the whole provider raised `TypeError` and the
   fallback chain was silently `binance → ccxt`. The network tests hid it behind
   `except Exception: pytest.skip(...)`. Offline kwarg-vs-`inspect.signature` checks live in
   `tests/unit_tests/infra/providers/test_yfinance_contract.py`; network tests must re-raise
   `TypeError`/`AttributeError` instead of skipping.
