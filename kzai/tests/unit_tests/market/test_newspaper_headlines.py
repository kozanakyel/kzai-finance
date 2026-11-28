"""Front-page headlines: the faithfulness check, one call per paper, the fallback path, the API view.

No network: the model is scripted (``tests/unit_tests/people/scripted_model.py``) and the store
is an in-memory fake. Headlines are presentation only; these tests also pin that a failing
headline step never changes what the daily run publishes.
"""
from __future__ import annotations

import json
from datetime import date, datetime

import pytest

from app.market.models import DailyNewspaper, NewspaperHeadline
from app.market.newspaper import headlines as hl
from app.market.newspaper.headlines import check, headline_edition, numbers_in, write_headlines
from app.market.newspaper.sections import GLOBAL_SYMBOL, headlines_view
from tests.unit_tests.people.scripted_model import Scripted

DAY = date(2026, 11, 9)
STAMP = datetime(2026, 11, 10, 0, 21, 5)
FRONT = ("Nvidia shares fell 4.2% after the company cut its data-center forecast, dragging the Nasdaq 100 "
         "down 1.8%. The Fed held rates at 4.25% and Powell said cuts are not on the table before March.")
MACRO = "US payrolls rose by 151,000 in October. Treasury yields climbed to 4.6% as the dollar firmed."


def _paper(digest: dict, stamp: datetime = STAMP) -> DailyNewspaper:
    return DailyNewspaper(date=DAY, generated_at=stamp, digest=digest)


def _answer(*lines: tuple[str, str, str | None]) -> str:
    return json.dumps({"sections": [{"section": s, "headline": h, "deck": d} for s, h, d in lines]})


class FakeStore:
    def __init__(self, papers: dict[str, DailyNewspaper], stored: list[NewspaperHeadline] | None = None):
        self.papers = papers
        self.rows: list[NewspaperHeadline] = list(stored or [])

    async def fetch_newspapers(self, symbol, start, end, editions=True):
        return [self.papers[symbol]] if symbol in self.papers else []

    async def fetch_newspaper_headlines(self, symbol, day):
        return [r for r in self.rows if r.symbol in (GLOBAL_SYMBOL, symbol) and r.paper_date == day]

    async def append_newspaper_headlines(self, rows):
        self.rows.extend(rows)


# ── the check ────────────────────────────────────────────────────────────────

def test_a_faithful_headline_passes():
    assert check(FRONT, "Nvidia slides 4.2% on a weaker data-center forecast",
                 "The Fed held rates at 4.25% and Powell ruled out cuts before March.") == []


def test_a_number_the_section_never_wrote_fails():
    problems = check(FRONT, "Nvidia slides 5% on a weaker forecast", None)
    assert problems and "5" in problems[0]


def test_numbers_match_with_or_without_thousands_separators():
    assert numbers_in("151,000 jobs and 4.60%") == {"151000", "4.6"}
    assert check(MACRO, "Payrolls rise by 151000 in October", None) == []


def test_a_name_the_section_never_wrote_fails():
    problems = check(FRONT, "Nvidia falls as Apple warns", None)
    assert any("Apple" in p for p in problems)


def test_names_are_matched_without_possessives_and_case():
    assert check(FRONT, "Chipmaker Nvidia's forecast cut drags the Nasdaq", None) == []


def test_lengths_and_a_single_sentence_deck():
    assert any("headline is" in p for p in check(FRONT, "Nvidia " + "falls " * 20, None))
    assert any("more than one sentence" in p
               for p in check(FRONT, "Nvidia falls", "Nvidia fell. The Fed held rates."))
    # "U.S." inside a sentence ends nothing
    us = "U.S. stocks fell as Nvidia cut its forecast."
    assert check(us, "Nvidia cuts its forecast", "U.S. stocks fell as Nvidia cut its forecast.") == []


def test_an_empty_headline_fails():
    assert check(FRONT, "  ", "A deck.") == ["empty headline"]


# ── one call per paper ───────────────────────────────────────────────────────

async def test_every_section_gets_a_row_and_bad_ones_are_null():
    paper = _paper({"front_page": FRONT, "macro_economic": MACRO, "regulatory_political": None, "markets": "Gold rose."})
    model = Scripted(_answer(
        ("front_page", "Nvidia slides 4.2% on a weaker data-center forecast", "The Fed held rates at 4.25%."),
        ("macro_economic", "Payrolls jump by 250,000", "Yields climbed to 4.6%."),
    ))
    batch = await write_headlines(GLOBAL_SYMBOL, paper, model=model.model, now=STAMP)

    rows = {r.section: r for r in batch.rows}
    assert set(rows) == {"front_page", "macro_economic", "regulatory_political", "markets"}
    assert rows["front_page"].headline.startswith("Nvidia slides")
    assert rows["macro_economic"].headline is None and "250000" in rows["macro_economic"].warning
    assert rows["regulatory_political"].headline is None and rows["regulatory_political"].warning == "empty section"
    assert rows["markets"].headline is None and rows["markets"].warning == "no headline in the answer"
    assert all(r.paper_generated_at == STAMP and r.prompt_version == hl.PROMPT_VERSION for r in rows.values())
    # the model saw only the non-empty sections, as stored
    sent = json.loads(model.calls[0]["user_prompt"])
    assert sent == {"front_page": FRONT, "macro_economic": MACRO, "markets": "Gold rose."}


async def test_the_dry_run_stores_nothing():
    store = FakeStore({GLOBAL_SYMBOL: _paper({"front_page": FRONT})})
    model = Scripted(_answer(("front_page", "Nvidia slides 4.2%", None)))
    status, batch = await headline_edition(store, GLOBAL_SYMBOL, DAY, write=False, model=model.model)
    assert status == "ok" and batch.rows[0].headline == "Nvidia slides 4.2%"
    assert store.rows == []


async def test_a_failed_call_stores_null_rows_with_the_reason():
    store = FakeStore({"BTCUSDT": _paper({"coin_news": FRONT, "social_pulse": MACRO})})
    model = Scripted(RuntimeError("overloaded"))
    status, batch = await headline_edition(store, "BTCUSDT", DAY, model=model.model)
    assert status == "failed"
    assert {r.section for r in store.rows} == {"coin_news", "social_pulse"}
    assert all(r.headline is None and "overloaded" in r.warning for r in store.rows)


async def test_a_paper_with_headlines_is_skipped_and_a_missing_paper_is_reported():
    stored = [NewspaperHeadline(symbol=GLOBAL_SYMBOL, paper_date=DAY, section="front_page", headline="x",
                                paper_generated_at=STAMP, generated_at=STAMP)]
    store = FakeStore({GLOBAL_SYMBOL: _paper({"front_page": FRONT})}, stored)
    assert (await headline_edition(store, GLOBAL_SYMBOL, DAY))[0] == "skipped"
    assert (await headline_edition(store, "ETHUSDT", DAY))[0] == "no_paper"


async def test_a_timeout_is_a_failure_not_an_error(monkeypatch):
    import asyncio

    async def slow(*_a, **_k):
        await asyncio.sleep(5)

    monkeypatch.setattr(hl, "write_headlines", slow)
    monkeypatch.setattr(hl, "STEP_TIMEOUT_S", 0.01)
    store = FakeStore({GLOBAL_SYMBOL: _paper({"front_page": FRONT})})
    status, _ = await headline_edition(store, GLOBAL_SYMBOL, DAY)
    assert status == "failed" and "TimeoutError" in store.rows[0].warning


# ── the daily run never breaks ───────────────────────────────────────────────

async def test_the_run_publishes_the_same_results_when_headlines_fail(monkeypatch):
    from scripts import daily_run

    async def ok(*_a, **_k):
        return "ok"

    async def boom(*_a, **_k):
        raise RuntimeError("headline step exploded")

    for step in ("run_prices_one", "run_paper_one", "run_sentiment_one", "run_crowd_one"):
        monkeypatch.setattr(daily_run, step, ok)
    monkeypatch.setattr(hl, "headline_edition", boom)
    results = await daily_run.run_symbol_one("BTCUSDT", DAY, store=None, population_id="crowd-v3", seed=1,
                                             skip_if_exists=False, paper_enabled=True)
    assert results == {"prices": "ok", "paper": "ok", "sentiment": "ok", "crowd": "ok"}


# ── the API view ─────────────────────────────────────────────────────────────

def _row(symbol, section, headline, at, deck="A deck."):
    return NewspaperHeadline(symbol=symbol, paper_date=DAY, section=section, headline=headline,
                             deck=deck if headline else None, paper_generated_at=STAMP, generated_at=at)


def test_the_view_puts_the_global_edition_first_and_the_newest_row_wins():
    rows = [
        _row("BTCUSDT", "coin_news", "Old", datetime(2026, 11, 10, 1)),
        _row("BTCUSDT", "coin_news", "New", datetime(2026, 11, 10, 2)),
        _row(GLOBAL_SYMBOL, "front_page", "Front", datetime(2026, 11, 10, 1)),
        _row(GLOBAL_SYMBOL, "macro_economic", None, datetime(2026, 11, 10, 1)),
        _row("ETHUSDT", "coin_news", "Other coin", datetime(2026, 11, 10, 1)),
    ]
    view = headlines_view(rows, "BTCUSDT")
    assert list(view) == ["front_page", "macro_economic", "coin_news"]
    assert view["coin_news"] == {"headline": "New", "deck": "A deck."}
    assert view["macro_economic"] is None
    assert headlines_view([], "BTCUSDT") is None


async def test_the_endpoint_shows_the_paper_when_headlines_cannot_be_read():
    from app.api.queries import load_newspaper

    class Store:
        async def fetch_newspapers(self, symbol, start, end, editions=True):
            return [_paper({"front_page": FRONT})]

        async def fetch_newspaper_headlines(self, symbol, day):
            raise RuntimeError("relation newspaper_headlines does not exist")

    view = await load_newspaper(Store(), "BTCUSDT", DAY)
    assert view["digest"]["front_page"] == FRONT and view["headlines"] is None


@pytest.mark.parametrize("symbol", ["BTCUSDT", GLOBAL_SYMBOL])
async def test_the_endpoint_carries_the_headlines(symbol):
    from app.api.queries import load_newspaper
    from app.api.schemas import NewspaperOut

    class Store:
        async def fetch_newspapers(self, symbol, start, end, editions=True):
            return [_paper({"front_page": FRONT})]

        async def fetch_newspaper_headlines(self, symbol, day):
            return [_row(GLOBAL_SYMBOL, "front_page", "Nvidia slides 4.2%", STAMP)]

    out = NewspaperOut(**await load_newspaper(Store(), symbol, DAY))
    assert out.headlines["front_page"].headline == "Nvidia slides 4.2%"
