"""The paper since 2026-11-09: global edition once a day, a coin's desk on demand, at most 15
Treg searches a coin's paper, fallbacks across Treg providers, nothing cut. Free tier: Treg,
the editors and the writers are fakes."""
from __future__ import annotations

import json
from datetime import date, datetime, timezone

import pytest

from app.infra.services.treg_service import TregCall, TregItem, TregSearch
from app.market.models import DailyNewspaper
from app.market.newspaper.daily_newspaper_chain import (
    DISTILLATION_FAILED_WARNING,
    get_or_create_daily_newspaper,
)
from app.market.newspaper.search import NewspaperSearch
from app.market.newspaper.sections import (
    DESK_SECTIONS,
    GLOBAL_SECTIONS,
    GLOBAL_SYMBOL,
    PAPER_SECTIONS,
    SEARCH_LIMIT,
    SearchBudget,
    merge_editions,
    merge_rows,
)
from app.market.newspaper.writer import Written
from tests.unit_tests.people.scripted_model import Scripted

pytestmark = pytest.mark.free

DAY = date(2026, 11, 9)
STAMP = datetime(2026, 11, 9, 12, tzinfo=timezone.utc)


def _items(provider: str, n: int = 4) -> list[TregItem]:
    return [TregItem(provider=provider, title=f"{provider} story {i}", url=f"https://{provider}.test/{i}",
                     published_at=STAMP, text="Full article text. " * 30) for i in range(n)]


class FakeTreg:
    """Answers every search; providers in ``down`` fail. Records every call."""

    def __init__(self, down: set[str] = frozenset()) -> None:
        self.down = set(down)
        self.calls: list[tuple[str, str]] = []

    async def news_search(self, provider, query, start, end, max_results=10, full_text=True):
        self.calls.append((provider, query))
        assert max_results == 10 and full_text
        if provider in self.down:
            return TregSearch(call=TregCall(endpoint_id=provider, status_code=500, error="down"))
        return TregSearch(call=TregCall(endpoint_id=provider, status_code=200), items=_items(provider))

    async def x_search(self, query, since, until, provider="anyapi", limit=20, ranking="Latest"):
        self.calls.append((f"x_{provider}", query))
        if f"x_{provider}" in self.down:
            return TregSearch(call=TregCall(endpoint_id=provider, status_code=500, error="down"))
        posts = [TregItem(provider=provider, author=f"a{i}", url=f"https://x.test/{i}", published_at=STAMP,
                          snippet=f"post {i}", metrics={"likes": 200 + i}) for i in range(5)]
        return TregSearch(call=TregCall(endpoint_id=provider, status_code=200), items=posts)


class FakeWriter:
    def __init__(self, fail: set[str] = frozenset()) -> None:
        self.fail = set(fail)
        self.seen: dict[str, list[str]] = {}

    async def write(self, section, report_date, sources, coin=None):
        self.seen[section] = [s.source_name for s in sources]
        if section in self.fail:
            raise RuntimeError("writer down")
        if not sources:
            return Written(None, 0.0)
        return Written(f"{section} written from {len(sources)} pages" + (f" about {coin['name']}" if coin else ""), 0.001)


class MemoryStore:
    def __init__(self) -> None:
        self.rows: dict[tuple[str, date], DailyNewspaper] = {}

    async def fetch_newspapers(self, symbol, start, end, editions=True):
        desks = [p for (s, d), p in self.rows.items() if s == symbol and start <= d <= end]
        if not editions or symbol == GLOBAL_SYMBOL:
            return desks
        globals_ = [p for (s, d), p in self.rows.items() if s == GLOBAL_SYMBOL and start <= d <= end]
        return merge_rows(symbol, desks, globals_)

    async def upsert_newspapers(self, symbol, papers):
        for p in papers:
            self.rows[(symbol, p.date)] = p


GLOBAL_ANSWER = json.dumps({k: {"query": f"{k} standing subject plus Nvidia CEO story", "short": f"{k} short"}
                            for k in ("macro_economic", "regulatory_political", "geopolitical_global",
                                      "markets_equities", "markets_broad")})
DESK_ANSWER = json.dumps({k: {"query": f"Starknet {k} query", "short": f"Starknet {k}"}
                          for k in ("coin_news", "market_analysis", "technical_trading", "social_web")})


async def _paper(symbol, store, treg, writer, *replies, create=True):
    editor = Scripted(*replies)
    search = NewspaperSearch(treg, perplexity=lambda q, s, e, n: treg.news_search("perplexity", q, s, e, n))
    paper = await get_or_create_daily_newspaper(symbol, DAY, store, create_if_missing=create,
                                                search=search, writer=writer, editor_model=editor.model)
    return paper, editor


# ── editions ─────────────────────────────────────────────────────────────

def _row(digest: dict, **kw) -> DailyNewspaper:
    return DailyNewspaper(date=DAY, generated_at=STAMP.replace(tzinfo=None), digest=digest, **kw)


def test_a_reader_gets_one_paper_global_sections_first() -> None:
    g = _row({s: s for s in GLOBAL_SECTIONS}, sources_ok=7, sources_total=7, warnings=["g"])
    d = _row({s: s for s in DESK_SECTIONS}, sources_ok=5, sources_total=5, warnings=["d"])
    merged = merge_editions(g, d)
    assert list(merged.digest) == list(PAPER_SECTIONS)
    assert (merged.sources_ok, merged.sources_total, merged.warnings) == (12, 12, ["g", "d"])
    assert merge_editions(None, d) is d and merge_editions(g, None) is g


def test_an_old_paper_without_a_global_edition_reads_as_before() -> None:
    old = _row({"macro_economic": "m", "social_pulse": "s"})
    assert merge_rows("BTCUSDT", [old], []) == [old]


def test_the_budget_refuses_past_its_limit() -> None:
    b = SearchBudget(2)
    assert b.take() and b.take() and not b.take() and b.used == 2


# ── the chain ────────────────────────────────────────────────────────────

async def test_the_first_coin_builds_the_global_edition_and_its_desk_within_fifteen_searches() -> None:
    store, treg, writer = MemoryStore(), FakeTreg(), FakeWriter()
    paper, editor = await _paper("STRKUSDT", store, treg, writer, GLOBAL_ANSWER, DESK_ANSWER)
    assert set(store.rows) == {(GLOBAL_SYMBOL, DAY), ("STRKUSDT", DAY)}
    assert len(treg.calls) == 12 <= SEARCH_LIMIT, "7 global + 5 desk, all planned searches succeed"
    assert list(paper.digest) == list(PAPER_SECTIONS) and all(paper.digest.values())
    assert paper.digest["markets"] == "markets written from 2 pages", "two beats feed markets"
    assert paper.digest["front_page"] == "front_page written from 2 pages", "two discovery searches"
    assert "Starknet" in paper.digest["coin_news"]
    providers = [p for p, _ in treg.calls]
    assert {"tavily", "exa", "keenable", "tinyfish", "perplexity", "x_tikhub"} <= set(providers)
    assert "standing subject plus Nvidia CEO story" in " ".join(q for _, q in treg.calls), "the editor's queries are searched"
    assert "Nvidia" not in editor.calls[1]["system_prompt"], "the desk editor's prompt holds no example to copy"
    assert "front_page" in editor.calls[1]["user_prompt"], "the desk editor reads the written front page"


async def test_a_second_coin_the_same_day_adds_only_its_desk() -> None:
    store, writer = MemoryStore(), FakeWriter()
    await _paper("BTCUSDT", store, FakeTreg(), writer, GLOBAL_ANSWER, DESK_ANSWER)
    treg = FakeTreg()
    paper, editor = await _paper("STRKUSDT", store, treg, writer, DESK_ANSWER)
    assert len(treg.calls) == 5 and len(editor.calls) == 1, "the global edition is not searched again"
    assert ("STRKUSDT", DAY) in store.rows and paper.digest["front_page"]


async def test_a_coin_asked_again_searches_nothing() -> None:
    store, writer = MemoryStore(), FakeWriter()
    first, _ = await _paper("BTCUSDT", store, FakeTreg(), writer, GLOBAL_ANSWER, DESK_ANSWER)
    treg = FakeTreg()
    again, editor = await _paper("BTCUSDT", store, treg, writer)
    assert treg.calls == [] and editor.calls == []
    assert again.digest == first.digest


async def test_read_only_never_searches() -> None:
    treg = FakeTreg()
    paper, _ = await _paper("BTCUSDT", MemoryStore(), treg, FakeWriter(), create=False)
    assert paper is None and treg.calls == []


async def test_a_failing_provider_falls_back_to_the_next_treg_provider() -> None:
    store, treg = MemoryStore(), FakeTreg(down={"tavily"})
    paper, _ = await _paper("BTCUSDT", store, treg, FakeWriter(), GLOBAL_ANSWER, DESK_ANSWER)
    macro = next(p for p in store.rows[(GLOBAL_SYMBOL, DAY)].payload["source_results"]
                 if p["query_category"] == "macro_economic")
    assert macro["source_name"] == "exa" and macro["rungs_tried"] == ["tavily"]
    assert "[tavily unusable:" in macro["content"]
    assert len(treg.calls) <= SEARCH_LIMIT
    assert paper.digest["macro_economic"]


async def test_when_every_provider_is_down_searching_stops_at_fifteen() -> None:
    treg = FakeTreg(down={"tavily", "exa", "keenable", "tinyfish", "perplexity", "x_tikhub", "x_anyapi"})
    paper, _ = await _paper("BTCUSDT", MemoryStore(), treg, FakeWriter(), GLOBAL_ANSWER, DESK_ANSWER)
    assert len(treg.calls) == SEARCH_LIMIT
    assert paper is None, "nothing usable is never stored"


async def test_an_editor_that_fails_leaves_the_standing_subjects() -> None:
    store, treg = MemoryStore(), FakeTreg()
    paper, _ = await _paper("BTCUSDT", store, treg, FakeWriter(), RuntimeError("haiku down"), RuntimeError("haiku down"))
    assert len(treg.calls) == 12 and paper.digest["macro_economic"]
    assert any("standing subjects" in w for w in paper.warnings)


async def test_a_section_the_writer_failed_is_written_again_from_the_stored_pages() -> None:
    store = MemoryStore()
    paper, _ = await _paper("BTCUSDT", store, FakeTreg(), FakeWriter(fail={"geopolitical_global"}),
                            GLOBAL_ANSWER, DESK_ANSWER)
    stored = store.rows[(GLOBAL_SYMBOL, DAY)]
    assert paper.digest["geopolitical_global"] is None and DISTILLATION_FAILED_WARNING in stored.warnings
    assert stored.payload["failed_sections"] == ["geopolitical_global"]
    treg = FakeTreg()
    healed, _ = await _paper("BTCUSDT", store, treg, FakeWriter())
    assert treg.calls == [], "no search to heal"
    assert healed.digest["geopolitical_global"] == "geopolitical_global written from 1 pages"
    assert DISTILLATION_FAILED_WARNING not in store.rows[(GLOBAL_SYMBOL, DAY)].warnings


async def test_every_section_gets_only_its_own_pages() -> None:
    writer = FakeWriter()
    await _paper("BTCUSDT", MemoryStore(), FakeTreg(), writer, GLOBAL_ANSWER, DESK_ANSWER)
    assert writer.seen["social_pulse"] == ["perplexity", "x_tikhub"]
    assert writer.seen["regulatory_political"] == ["keenable"]
    assert writer.seen["geopolitical_global"] == ["exa"]
