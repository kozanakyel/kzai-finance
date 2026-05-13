# infra/services/providers — Price Data Provider Layer

## Purpose

This package implements the `IFinancialDataProvider` interface defined in `core/interfaces/financial_data_provider.py`.
It provides resilient, multi-source OHLCV data acquisition with automatic fallback.

## Files

| File | Class | Notes |
| :--- | :--- | :--- |
| `binance_provider.py` | `BinanceDataProvider` | Wraps `BinanceService`; provides `buy_volume`, `sell_volume`, `buy_sell_ratio` |
| `yfinance_provider.py` | `YFinanceDataProvider` | `yf.download()` — no API key; `buy/sell = None`; works in sandboxes |
| `ccxt_provider.py` | `CCXTDataProvider` | `ccxt.binance().fetch_ohlcv()` wrapped in `asyncio.to_thread()`; `buy/sell = None` |
| `fallback_provider.py` | `FallbackDataProvider` | Tries providers in order; logs warning per failure; raises `ExternalAPIError` only when all fail |
| `factory.py` | `create_price_provider()` | Reads `settings.price_provider_order`; constructs `FallbackDataProvider` |

## Interface Contract

All providers accept **Binance-format symbols** as input (e.g. `"BTCUSDT"`). Internal `normalize_symbol()` converts to
the native format of the provider. Callers never need to know about provider-specific symbol formats.

Output is always `list[OHLCVBar]` — a normalized Pydantic model from `core/interfaces/financial_data_provider.py`.

```
OHLCVBar.buy_sell_ratio = None   → yfinance / CCXT (no taker split available)
OHLCVBar.buy_sell_ratio = float  → Binance (buy volume / total volume)
```

`PriceAgent` defaults `buy_sell_ratio = 1.0` (neutral) when the field is `None`.

## Symbol Mapping

```
BTCUSDT → BTC-USD   (Yahoo Finance)
BTCUSDT → BTC/USDT  (CCXT)
```

Mapping tables live in `core/interfaces/financial_data_provider.py`:
`binance_to_yahoo(symbol)` and `binance_to_ccxt(symbol)`.

## Default Provider Order

```
Binance → YFinance → CCXT
```

Override via `settings.price_provider_order = ["yfinance", "ccxt"]` to skip Binance in sandboxes.

## Rules

1. **Never import from `ai/` or other `infra/services/` modules.** Only `core/` dependencies.
2. **`normalize_symbol()` must be idempotent.** Calling it twice should produce the same result.
3. **`get_ohlcv()` is always async.** Sync clients (Binance, CCXT) must be wrapped with `asyncio.to_thread()`.
4. **Return empty list, don't raise, on no-data.** Fallback provider will try the next provider.
5. **Set `OHLCVBar.provider`** to the provider's name string (`"binance"`, `"yfinance"`, `"ccxt"`).
