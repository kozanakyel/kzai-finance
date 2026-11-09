"""The asset registry, the coin search and the digest budget — free tier."""
from __future__ import annotations

from pathlib import Path

import httpx
import pytest

import app.market.assets as registry
from app.infra.prices.treg_tiingo_provider import TregTiingoCryptoProvider
from app.infra.prices.treg_twelvedata_provider import TregTwelveDataProvider
from app.infra.prices.yfinance_provider import YFinanceDataProvider
from app.infra.services.coingecko_service import search_coin
from app.market.newspaper.daily_newspaper_chain import coin_of
from app.market.newspaper.writer import split_sources
from app.shared.errors import UnknownAssetError


def test_the_seed_coins_are_registered_and_print_their_own_way() -> None:
    for symbol in ("BTCUSDT", "ETHUSDT", "SOLUSDT", "PAXGUSDT", "STRKUSDT"):
        assert registry.get_asset(symbol).symbol == symbol
    strk = registry.get_asset("strkusdt ")
    assert strk.fmt_price(0.04083) == "$0.0408"
    assert strk.fmt_units(12500, signed=True) == "+12,500.0000 STRK"
    assert registry.get_asset("ETHUSDT").fmt_price(2235.553) == "$2,235.55"
    assert strk.prompt_block() == {"symbol": "STRKUSDT", "name": "Starknet", "unit": "STRK"}


def test_an_unknown_symbol_names_the_way_to_register_it() -> None:
    with pytest.raises(UnknownAssetError) as err:
        registry.get_asset("NOPEUSDT")
    assert "assets-register --symbol NOPEUSDT" in str(err.value) and "BTCUSDT" in str(err.value)


def test_providers_read_their_symbol_from_the_registry() -> None:
    assert YFinanceDataProvider().normalize_symbol("STRKUSDT") == "STRK22691-USD"
    assert YFinanceDataProvider().normalize_symbol("ARBUSDT") == "ARB-USD", "unregistered coins fall back to the rule"
    assert TregTiingoCryptoProvider.normalize_symbol(None, "STRKUSDT") == "strkusd"
    assert TregTwelveDataProvider.normalize_symbol(None, "STRKUSDT") == "STRK/USD"


def test_a_registered_row_is_source_that_reads_back_the_same() -> None:
    source = Path(registry.__file__).read_text(encoding="utf-8")
    asset = registry.make_asset("ARBUSDT", "Arbitrum", "arbitrum", "arbitrum OR $ARB", ["Arbitrum", "ARB"], 4, 6.0)
    written = registry.insert_row(source, asset)
    assert written.index("ARBUSDT") < written.index(registry.MARKER), "the row sits above the marker"
    namespace: dict = {}
    exec(compile(written, "assets", "exec"), namespace)  # noqa: S102 - our own source
    assert namespace["ASSETS"]["ARBUSDT"].model_dump() == asset.model_dump()
    with pytest.raises(ValueError, match="already registered"):
        registry.insert_row(source, registry.get_asset("BTCUSDT"))


async def test_the_coin_search_takes_the_exact_ticker_only() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.params["query"] == "ARB"
        return httpx.Response(200, json={"coins": [
            {"id": "arbi-pepe", "name": "Arbi Pepe", "symbol": "ARBIP"},
            {"id": "arbitrum", "name": "Arbitrum", "symbol": "ARB"},
        ]})

    match = await search_coin("ARB", transport=httpx.MockTransport(handler))
    assert match is not None and match.coingecko_id == "arbitrum" and match.name == "Arbitrum"
    assert await search_coin("ZZZ", transport=httpx.MockTransport(lambda r: httpx.Response(200, json={"coins": []}))) is None


def test_the_desk_editor_is_told_the_coin_it_is_writing_about() -> None:
    sent = coin_of("STRKUSDT")
    assert sent["name"] == "Starknet" and "StarkWare" in sent["keywords"] and sent["ticker"] == "STRK"
    unknown = coin_of("ABCUSDT")
    assert unknown["name"] == "ABC" and unknown["keywords"] == ["ABC"]


def test_every_source_goes_in_whole_and_a_long_section_is_split_never_cut() -> None:
    sources = [{"source": "s", "content": "x" * n} for n in (100, 200, 5000)]
    assert [len(s["content"]) for s in split_sources(sources)[0]] == [100, 200, 5000]
    batches = split_sources(sources, per_call=1000)
    assert sum(len(p["content"]) for b in batches for p in b) == 5300, "every character is kept"
    assert all(sum(len(p["content"]) for p in b) <= 1000 for b in batches)
    assert [p["source"] for b in batches for p in b][2:4] == ["s (part 1/5)", "s (part 2/5)"]
