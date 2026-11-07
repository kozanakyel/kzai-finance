"""The asset registry: everything the pipeline needs to know about a coin, in one row.

A symbol is always Binance style (``BTCUSDT``). The registry says how each provider
names it, what the newspaper searches for, what the unit is called and how prices
are printed. Unknown symbols fail fast with ``UnknownAssetError``.

Seeds live in ``_SEED`` below. ``assets.json`` next to this module (optional, written
by ``main.py assets-register``) adds or overrides rows without a code change; it is
read once at import. Only the standard library is used, as ``core`` requires.
"""
from __future__ import annotations

import json
from pathlib import Path

from pydantic import BaseModel, Field

from core.exceptions.errors import UnknownAssetError

OVERLAY_PATH = Path(__file__).with_name("assets.json")


class Asset(BaseModel):
    """One registered asset. ``symbol`` is the key everywhere in the repo."""

    symbol: str = Field(pattern=r"^[A-Z0-9]{2,12}(USDT|USD|USDC|BTC)$")
    display_name: str
    base: str
    quote: str = "USDT"
    yahoo_ticker: str
    tiingo_pair: str
    twelvedata_symbol: str
    coingecko_id: str | None = None
    x_terms: str                          # X advanced-search clause for the social page
    news_keywords: list[str] = Field(default_factory=list)
    unit_name: str                        # "BTC", "ETH" ... what a wallet holds
    price_decimals: int = Field(ge=0, le=8, default=2)
    typical_daily_vol_pct: float = Field(gt=0.0)   # a rough scale for later threshold work

    def fmt_price(self, value: float, prefix: str = "$") -> str:
        """``$75,742.61`` for BTC, ``$0.0408`` for STRK: the registry decides the decimals."""
        return f"{prefix}{value:,.{self.price_decimals}f}"

    def fmt_units(self, value: float, signed: bool = False) -> str:
        """``0.4321 BTC`` or ``+12,500.0000 STRK``: four decimals, the unit name after."""
        return f"{value:{'+' if signed else ''},.4f} {self.unit_name}"


def _row(symbol: str, name: str, base: str, coingecko: str, x_terms: str, keywords: list[str],
         decimals: int, vol: float) -> Asset:
    return Asset(
        symbol=symbol, display_name=name, base=base, quote="USDT",
        yahoo_ticker=f"{base}-USD", tiingo_pair=f"{base.lower()}usd", twelvedata_symbol=f"{base}/USD",
        coingecko_id=coingecko, x_terms=x_terms, news_keywords=keywords, unit_name=base,
        price_decimals=decimals, typical_daily_vol_pct=vol,
    )


_SEED: dict[str, Asset] = {
    a.symbol: a for a in (
        _row("BTCUSDT", "Bitcoin", "BTC", "bitcoin", "bitcoin OR btc OR #bitcoin",
             ["bitcoin", "BTC", "spot bitcoin ETF"], 2, 2.5),
        _row("ETHUSDT", "Ethereum", "ETH", "ethereum", "ethereum OR eth OR #ethereum OR $ETH",
             ["ethereum", "ETH", "ether ETF", "staking"], 2, 3.5),
        _row("SOLUSDT", "Solana", "SOL", "solana", "solana OR sol OR #solana",
             ["solana", "SOL"], 2, 5.0),
        _row("PAXGUSDT", "PAX Gold", "PAXG", "pax-gold", "paxg OR #paxg OR \"tokenized gold\"",
             ["PAX Gold", "PAXG", "gold price", "tokenized gold"], 2, 1.0),
        _row("STRKUSDT", "Starknet", "STRK", "starknet", "starknet OR #starknet OR $STRK",
             ["Starknet", "STRK", "StarkWare"], 4, 7.0),
    )
}


def _load_overlay(path: Path = OVERLAY_PATH) -> dict[str, Asset]:
    if not path.exists():
        return {}
    rows = json.loads(path.read_text(encoding="utf-8"))
    return {row["symbol"]: Asset.model_validate(row) for row in rows}


ASSETS: dict[str, Asset] = {**_SEED, **_load_overlay()}


def get_asset(symbol: str) -> Asset:
    """The registry row for a Binance-style symbol; ``UnknownAssetError`` when absent."""
    key = symbol.strip().upper()
    try:
        return ASSETS[key]
    except KeyError:
        raise UnknownAssetError(key, sorted(ASSETS)) from None


def is_registered(symbol: str) -> bool:
    return symbol.strip().upper() in ASSETS


def all_assets() -> list[Asset]:
    return [ASSETS[k] for k in sorted(ASSETS)]


def register_asset(asset: Asset, path: Path = OVERLAY_PATH) -> Path:
    """Add or replace a row in the overlay file and in the live registry."""
    overlay = _load_overlay(path)
    overlay[asset.symbol] = asset
    path.write_text(
        json.dumps([a.model_dump() for a in overlay.values()], ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    ASSETS[asset.symbol] = asset
    return path


__all__ = ["ASSETS", "Asset", "OVERLAY_PATH", "all_assets", "get_asset", "is_registered", "register_asset"]
