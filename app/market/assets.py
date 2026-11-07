"""The asset registry: everything the pipeline needs to know about a coin, in one row.

A symbol is always Binance style (``BTCUSDT``). The registry says how each provider
names it, what the newspaper searches for, what the unit is called and how prices are
printed. An unknown symbol fails fast with ``UnknownAssetError``. Add a coin with
``python main.py assets-register --symbol ABCUSDT``, which writes a row below; the row
is reviewed in a diff, like a person's folder.
"""
from __future__ import annotations

from pydantic import BaseModel, Field

from app.shared.errors import UnknownAssetError


class Asset(BaseModel):
    """One registered asset. ``symbol`` is the key everywhere in the repo."""

    symbol: str = Field(pattern=r"^[A-Z0-9]{2,12}(USDT|USD|USDC)$")
    display_name: str
    base: str
    quote: str = "USDT"
    yahoo_ticker: str
    tiingo_pair: str
    twelvedata_symbol: str
    coingecko_id: str | None = None
    x_terms: str                          # X advanced-search clause for the social page
    news_keywords: list[str] = Field(default_factory=list)
    unit_name: str                        # what a wallet holds, e.g. "ETH"
    price_decimals: int = Field(ge=0, le=8, default=2)
    typical_daily_vol_pct: float = Field(gt=0.0)   # a rough scale for later threshold work

    def fmt_price(self, value: float, prefix: str = "$") -> str:
        """``$2,235.55`` for ETH, ``$0.0408`` for STRK: the registry decides the decimals."""
        return f"{prefix}{value:,.{self.price_decimals}f}"

    def fmt_units(self, value: float, signed: bool = False) -> str:
        """``0.4321 ETH`` or ``+12,500.0000 STRK``: four decimals, the unit name after."""
        return f"{value:{'+' if signed else ''},.4f} {self.unit_name}"

    def prompt_block(self) -> dict[str, str]:
        """What a person and the analyst are told about the coin they are looking at."""
        return {"symbol": self.symbol, "name": self.display_name, "unit": self.unit_name}


def make_asset(
    symbol: str, name: str, coingecko_id: str | None, x_terms: str, keywords: list[str], decimals: int, vol: float,
    yahoo_ticker: str | None = None,
) -> Asset:
    """One row from the few facts that differ between coins."""
    base = symbol.removesuffix("USDT").removesuffix("USDC").removesuffix("USD")
    return Asset(
        symbol=symbol, display_name=name, base=base, quote="USDT",
        yahoo_ticker=yahoo_ticker or f"{base}-USD", tiingo_pair=f"{base.lower()}usd", twelvedata_symbol=f"{base}/USD",
        coingecko_id=coingecko_id, x_terms=x_terms, news_keywords=keywords, unit_name=base,
        price_decimals=decimals, typical_daily_vol_pct=vol,
    )


ASSETS: dict[str, Asset] = {
    a.symbol: a for a in (
        make_asset("BTCUSDT", "Bitcoin", "bitcoin", "bitcoin OR btc OR #bitcoin",
                   ["bitcoin", "BTC", "spot bitcoin ETF"], 2, 2.5),
        make_asset("ETHUSDT", "Ethereum", "ethereum", "ethereum OR eth OR #ethereum",
                   ["ethereum", "ETH", "ether ETF", "staking"], 2, 3.5),
        make_asset("SOLUSDT", "Solana", "solana", "solana OR sol OR #solana",
                   ["solana", "SOL"], 2, 5.0),
        make_asset("PAXGUSDT", "PAX Gold", "pax-gold", 'paxg OR #paxg OR "tokenized gold"',
                   ["PAX Gold", "PAXG", "gold price", "tokenized gold"], 2, 1.0),
        make_asset("STRKUSDT", "Starknet", "starknet", "starknet OR #starknet OR $STRK",
                   ["Starknet", "STRK", "StarkWare"], 4, 7.0, yahoo_ticker="STRK22691-USD"),
        # assets-register adds rows above this line
    )
}


MARKER = "# assets-register adds rows above this line"


def render_row(asset: Asset) -> str:
    """The ``make_asset(...)`` source line for ``asset``, as ``assets-register`` writes it."""
    ticker = "" if asset.yahoo_ticker == f"{asset.base}-USD" else f", yahoo_ticker={asset.yahoo_ticker!r}"
    return (
        f"make_asset({asset.symbol!r}, {asset.display_name!r}, {asset.coingecko_id!r}, {asset.x_terms!r},\n"
        f"                   {asset.news_keywords!r}, {asset.price_decimals}, {asset.typical_daily_vol_pct}{ticker}),"
    )


def insert_row(source: str, asset: Asset) -> str:
    """This module's source with one more row above the marker. Pure; the CLI writes it."""
    if f"make_asset({asset.symbol!r}" in source or f'make_asset("{asset.symbol}"' in source:
        raise ValueError(f"{asset.symbol} is already registered")
    if MARKER not in source:
        raise ValueError("the marker line is missing from the registry")
    return source.replace(f"        {MARKER}", f"        {render_row(asset)}\n        {MARKER}", 1)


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


def asset_for_base(base: str) -> Asset | None:
    """The row whose base ticker is ``base`` (``BTC``), when one is registered."""
    return next((a for a in ASSETS.values() if a.base == base.strip().upper()), None)


__all__ = [
    "ASSETS", "Asset", "MARKER", "all_assets", "asset_for_base", "get_asset", "insert_row", "is_registered",
    "make_asset", "render_row",
]
