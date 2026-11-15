"""The anchor step inside the daily run: it never breaks the run. Free.

``store=None`` makes the step fail for real, on its first read.
"""
from __future__ import annotations

from datetime import date

import pytest

pytestmark = pytest.mark.free

DAY = date(2026, 11, 14)
STEPS = ("run_prices_one", "run_paper_one", "run_sentiment_one", "run_headlines_one")


def _steps(monkeypatch, daily_run, crowd: str) -> None:
    async def ok(*_a, **_k):
        return "ok"

    async def crowd_step(*_a, **_k):
        return crowd

    for step in STEPS:
        monkeypatch.setattr(daily_run, step, ok)
    monkeypatch.setattr(daily_run, "run_crowd_one", crowd_step)


async def test_the_anchor_step_reports_a_failure_and_never_raises():
    from scripts import daily_run

    assert await daily_run.run_anchor_one("BTCUSDT", DAY, None, "crowd-v3") == "failed"


@pytest.mark.parametrize("crowd", ["ok", "skipped"])
async def test_the_run_publishes_the_same_results_when_the_anchor_step_fails(monkeypatch, crowd):
    from scripts import daily_run

    _steps(monkeypatch, daily_run, crowd)
    results = await daily_run.run_symbol_one("BTCUSDT", DAY, store=None, population_id="crowd-v3", seed=1,
                                             skip_if_exists=True, paper_enabled=True)
    assert results == {"prices": "ok", "paper": "ok", "sentiment": "ok", "crowd": crowd}


@pytest.mark.parametrize("crowd", ["failed", "ran-but-not-persisted"])
async def test_a_day_that_was_not_stored_is_not_anchored(monkeypatch, crowd):
    from scripts import daily_run

    called = []

    async def anchor(*args, **_k):
        called.append(args)

    _steps(monkeypatch, daily_run, crowd)
    monkeypatch.setattr(daily_run, "run_anchor_one", anchor)
    await daily_run.run_symbol_one("BTCUSDT", DAY, store=None, population_id="crowd-v3", seed=1,
                                   skip_if_exists=True, paper_enabled=False)
    assert called == []
