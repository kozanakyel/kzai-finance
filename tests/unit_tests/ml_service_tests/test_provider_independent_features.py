"""The XGBoost feature set must not encode which provider supplied the bar.

Only Binance exposes the taker buy/sell split. `PriceAgent` writes a neutral
`1.0` for yfinance/CCXT where Binance writes a measured ~0.5, so while
`buy_sell_ratio` was a model input the column carried provider identity rather
than market behaviour — and with yfinance now leading `price_provider_order`,
every new row would have flipped to the constant.

`buy_sell_ratio` is still fetched, stored and rendered in reports; it is simply
absent from `ModelTrainer.FEATURE_NAMES`. These tests pin that, and pin the
provider order that motivated it. Pure in-memory — no network, no DB, no LLM.
"""
from __future__ import annotations

from datetime import date, timedelta

import pytest

from ai.ml.feature_engineering import FeatureEngineer
from ai.ml.trainer import ModelTrainer
from ai.prompts.crypto.report_writer_prompt import FEATURE_LABELS
from core.config.settings import Settings
from core.domain.entities import DailyPrice, DailySentiment


START = date(2026, 8, 1)

# The split a Binance bar reports vs the neutral placeholder every other
# provider gets. The exact values matter only in that they differ.
BINANCE_RATIO = 0.512
YFINANCE_RATIO = 1.0


def _price(offset: int, close: float, buy_sell_ratio: float) -> DailyPrice:
    return DailyPrice(
        date=START + timedelta(days=offset),
        open=close,
        high=close * 1.01,
        low=close * 0.99,
        close=close,
        volume=1_000.0,
        buy_volume=1_000.0 * buy_sell_ratio,
        sell_volume=1_000.0 * (1 - buy_sell_ratio),
        price_change_pct=0.5,
        volatility=2.0,
        buy_sell_ratio=buy_sell_ratio,
    )


def _sentiment(offset: int) -> DailySentiment:
    return DailySentiment(
        date=START + timedelta(days=offset),
        politics_sentiment=0.1,
        fed_sentiment=-0.2,
        trader_sentiment=0.3,
        bitcoin_sentiment=0.4,
        overall_sentiment=0.15,
    )


CLOSES = [100.0, 105.0, 99.0, 101.0, 106.0]


def _matrix(buy_sell_ratio: float):
    engineer = FeatureEngineer()
    prices = [_price(i, c, buy_sell_ratio) for i, c in enumerate(CLOSES)]
    sentiments = [_sentiment(i) for i in range(len(CLOSES))]
    features = engineer.build_feature_matrix(prices, sentiments)
    return engineer.to_numpy(features)


# ── The contract ─────────────────────────────────────────────────────────────

def test_buy_sell_ratio_is_not_a_model_input() -> None:
    assert "buy_sell_ratio" not in FeatureEngineer.get_feature_names()
    assert "buy_sell_ratio" not in ModelTrainer.FEATURE_NAMES


def test_feature_names_are_the_expected_nine_in_order() -> None:
    """Order is index-sensitive — XGBoost aligns by column position."""
    assert FeatureEngineer.get_feature_names() == [
        "close",
        "volume",
        "price_change_pct",
        "volatility",
        "politics_sentiment",
        "fed_sentiment",
        "trader_sentiment",
        "bitcoin_sentiment",
        "overall_sentiment",
    ]


def test_matrix_width_matches_the_declared_feature_names() -> None:
    X, _, _ = _matrix(BINANCE_RATIO)
    assert X.shape[1] == len(FeatureEngineer.get_feature_names()) == 9


def test_feature_labels_stay_in_sync_with_feature_names() -> None:
    """`ai/prompts/AGENTS.md`: same keys, or report labels drift from the model."""
    assert set(FEATURE_LABELS) == set(ModelTrainer.FEATURE_NAMES)


# ── The regression ───────────────────────────────────────────────────────────

def test_same_market_from_two_providers_yields_an_identical_feature_matrix() -> None:
    """Binance-split rows and yfinance-placeholder rows must train identically."""
    binance_X, binance_y, binance_dates = _matrix(BINANCE_RATIO)
    yfinance_X, yfinance_y, yfinance_dates = _matrix(YFINANCE_RATIO)

    assert binance_X.shape == yfinance_X.shape
    assert (binance_X == yfinance_X).all()
    assert (binance_y == yfinance_y).all()
    assert binance_dates == yfinance_dates


def test_the_ratio_would_have_split_the_matrix_before_the_fix() -> None:
    """Guards the test above from passing for the wrong reason.

    The two providers really do disagree on this column — the matrices match
    only because the column was removed, not because the inputs were identical.
    """
    engineer = FeatureEngineer()
    binance = engineer.build_feature_matrix(
        [_price(i, c, BINANCE_RATIO) for i, c in enumerate(CLOSES)],
        [_sentiment(i) for i in range(len(CLOSES))],
    )
    yfinance = engineer.build_feature_matrix(
        [_price(i, c, YFINANCE_RATIO) for i, c in enumerate(CLOSES)],
        [_sentiment(i) for i in range(len(CLOSES))],
    )
    assert binance[0].buy_sell_ratio != yfinance[0].buy_sell_ratio


def test_buy_sell_ratio_is_still_carried_on_the_feature_rows() -> None:
    """Dropped from the model, not from the data — reports still render it."""
    engineer = FeatureEngineer()
    features = engineer.build_feature_matrix(
        [_price(i, c, BINANCE_RATIO) for i, c in enumerate(CLOSES)],
        [_sentiment(i) for i in range(len(CLOSES))],
    )
    assert features[0].buy_sell_ratio == pytest.approx(BINANCE_RATIO)


# ── Provider order ───────────────────────────────────────────────────────────

def test_default_provider_order_leads_with_yfinance() -> None:
    """yfinance needs no API key; Binance stays in the chain behind it."""
    order = Settings().price_provider_order
    assert order[0] == "yfinance"
    assert "binance" in order
