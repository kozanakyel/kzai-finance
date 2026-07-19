"""`main.py metrics` CLI — argument routing and output, with no network access."""
from __future__ import annotations

import json
import math

import pytest

import main


def _closes(n: int = 400) -> list[float]:
    prices = [100.0]
    for i in range(n):
        prices.append(prices[-1] * (1.0 + 0.012 * math.sin(i * 1.7) + 0.005 * math.sin(i * 0.37)))
    return prices


@pytest.fixture
def offline_provider(monkeypatch):
    """Replace the provider loader so the command never touches the network."""
    async def _fake(symbol, days, provider_order):
        return _closes(), f"fake:{','.join(provider_order or ['default'])}"

    monkeypatch.setattr(main, "_load_closes_from_provider", _fake)


# ── Argument parsing ─────────────────────────────────────────────────────────

def test_metrics_is_recognised_as_a_subcommand() -> None:
    """Regression guard for the command whitelist in parse_args.

    An unknown first token is silently rewritten to `analysis`, so forgetting to
    whitelist a new subcommand makes it run the wrong pipeline instead of failing.
    """
    args = main.parse_args(["metrics", "--symbol", "ETHUSDT"])
    assert args.command == "metrics"
    assert args.symbol == "ETHUSDT"


def test_metrics_defaults() -> None:
    args = main.parse_args(["metrics"])
    assert args.window == main.DEFAULT_RECENT_WINDOW_DAYS == 90
    assert args.full_window == main.DEFAULT_FULL_WINDOW_DAYS == 365
    assert args.source == "provider"
    assert args.provider_order is None
    assert args.json_out is None


def test_source_choices_are_restricted() -> None:
    with pytest.raises(SystemExit):
        main.parse_args(["metrics", "--source", "carrier-pigeon"])


# ── Handler behaviour ────────────────────────────────────────────────────────

async def test_prints_both_windows(offline_provider, capsys) -> None:
    await main.handle_metrics_command(main.parse_args(["metrics"]))
    out = capsys.readouterr().out
    assert "STYLIZED FACTS" in out
    assert "recent_90d" in out and "full_365d" in out
    assert "excess_kurtosis" in out
    assert "Zero LLM calls" in out


async def test_provider_order_is_forwarded(offline_provider, capsys) -> None:
    await main.handle_metrics_command(
        main.parse_args(["metrics", "--provider-order", "yfinance,ccxt_kraken"])
    )
    assert "fake:yfinance,ccxt_kraken" in capsys.readouterr().out


async def test_short_history_prints_na_not_a_fabricated_number(monkeypatch, capsys) -> None:
    async def _short(symbol, days, provider_order):
        return _closes(20), "fake"

    monkeypatch.setattr(main, "_load_closes_from_provider", _short)
    await main.handle_metrics_command(main.parse_args(["metrics"]))
    out = capsys.readouterr().out
    assert "n/a" in out
    assert "hill_right" in out


async def test_empty_history_exits_cleanly(monkeypatch, capsys) -> None:
    async def _empty(symbol, days, provider_order):
        return [], "fake"

    monkeypatch.setattr(main, "_load_closes_from_provider", _empty)
    await main.handle_metrics_command(main.parse_args(["metrics"]))
    assert "No usable price history" in capsys.readouterr().out


async def test_json_out_is_written_and_parsable(offline_provider, tmp_path) -> None:
    target = tmp_path / "metrics.json"
    await main.handle_metrics_command(
        main.parse_args(["metrics", "--json-out", str(target)])
    )
    payload = json.loads(target.read_text(encoding="utf-8"))
    assert set(payload) == {
        "symbol", "source", "closes_loaded", "latest_rsi", "recent", "full", "drift"
    }
    assert payload["recent"]["n_observations"] == 90
    assert payload["drift"]["distance"] >= 0.0
