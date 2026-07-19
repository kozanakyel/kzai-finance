# infra/services/providers — Price Data Provider Layer

## Purpose
Implements `IFinancialDataProvider` (defined in `core/interfaces/financial_data_provider.py`): resilient, multi-source OHLCV acquisition with automatic fallback (Binance → yfinance → CCXT by default, ordered by `settings.price_provider_order`). The `FallbackDataProvider` tries providers in order and raises `ExternalAPIError` only when all fail.

## Interface Contract
- **All providers accept Binance-format symbols** (e.g. `"BTCUSDT"`) and convert internally via `normalize_symbol()`. Callers never handle provider-specific symbol formats.
- **Output is always `list[OHLCVBar]`.** `buy_sell_ratio` is a `float` only for Binance (which exposes the taker split); it is `None` for yfinance/CCXT. `PriceAgent` treats `None` as neutral (`1.0`).
- Symbol-mapping tables (`binance_to_yahoo`, `binance_to_ccxt`) live in `core/interfaces/financial_data_provider.py` — read them there, don't duplicate the mappings.

## Rules
1. **Only `core/` dependencies.** Never import from `ai/` or from other `infra/services/` modules.
2. **`normalize_symbol()` must be idempotent** — calling it twice yields the same result.
3. **`get_ohlcv()` is always async.** Wrap sync clients (Binance, CCXT) in `asyncio.to_thread()`.
4. **Return an empty list, don't raise, on no-data** — the fallback provider then tries the next source.
5. **Set `OHLCVBar.provider`** to the provider's name string (`"binance"`, `"yfinance"`, `"ccxt"`).
