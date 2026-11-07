from app.shared.symbols import normalize_symbol, symbol_to_asset


def test_normalize_symbol_adds_quote():
    assert normalize_symbol("btc") == "BTCUSDT"
    assert normalize_symbol("ETH", quote="USDT") == "ETHUSDT"


def test_normalize_symbol_keeps_existing_pair():
    assert normalize_symbol("btcusdt") == "BTCUSDT"
    assert normalize_symbol("ETHUSDT") == "ETHUSDT"


def test_symbol_to_asset():
    assert symbol_to_asset("BTCUSDT") == "BTC"
    assert symbol_to_asset("ethusdt") == "ETH"
    assert symbol_to_asset("SOL") == "SOL"
