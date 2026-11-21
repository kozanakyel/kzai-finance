"""One fixed search source per person, a ladder behind it, every result kept with its date
(owner, 2026-11-09), Perplexity searched directly with a date filter, the replay rule and the
recorded cost. Free tier: fakes only, no network."""
from __future__ import annotations

import json
from datetime import date, datetime, timedelta, timezone
from types import SimpleNamespace

import pytest

from app.crowd import population as homes
from app.crowd.spec import PersonaSpec
from app.infra.services.perplexity_search import search_body
from app.infra.services.treg_service import (
    TregCall,
    TregItem,
    TregSearch,
    news_request,
    normalize_perplexity,
)
from app.people.models import SEARCH_PROVIDERS, Tools, WebSearchBudget
from app.people.tools import (
    SEARCH_ASK,
    SearchAnswer,
    ToolRunner,
    ToolSnapshot,
    label_search_results,
    make_searcher,
    treg_item_result,
)

pytestmark = pytest.mark.free
DAY = date(2026, 10, 16)
OWNER_CHOICE = {
    "CAUT-04": "tavily", "CAUT-05": "perplexity", "CAUT-06": "keenable", "METH-03": "exa",
    "METH-04": "perplexity", "SPEC-03": "tinyfish", "SPEC-04": "keenable", "WHALE-01": "perplexity",
}


def _at(day: int, hour: int = 12) -> datetime:
    return datetime(2026, 10, day, hour, tzinfo=timezone.utc)


class FakeTreg:
    """Answers per provider: a list of (day, hour) dates, or None for an HTTP 503."""

    def __init__(self, answers: dict[str, list | None], cost_micro: dict[str, int] | None = None) -> None:
        self.answers = answers
        self.cost_micro = cost_micro or {}
        self.calls: list[tuple[str, str, date, date, int, bool]] = []

    async def news_search(self, provider, query, start, end, max_results=10, full_text=True) -> TregSearch:
        self.calls.append((provider, query, start, end, max_results, full_text))
        dates = self.answers.get(provider, [])
        if dates is None:
            return TregSearch(call=TregCall(endpoint_id=provider, status_code=503, error="pool exhausted"))
        items = [TregItem(provider=provider, title=f"{provider} {i}", url=f"https://{provider}/{i}",
                          published_at=_at(*d) if d else None, snippet="s") for i, d in enumerate(dates)]
        return TregSearch(call=TregCall(endpoint_id=provider, status_code=200,
                                        cost_micro=self.cost_micro.get(provider, 0)), items=items)


class FakeTavily:
    def __init__(self, results: list[dict] | Exception) -> None:
        self.results = results
        self.calls: list[dict] = []

    async def search(self, query, search_depth="basic", topic="general", max_results=5, **kw):
        self.calls.append({"query": query, "search_depth": search_depth, "topic": topic, "max_results": max_results})
        if isinstance(self.results, Exception):
            raise self.results
        return SimpleNamespace(results=self.results)


def test_a_person_ladder_is_their_provider_then_tavily_tinyfish_keenable() -> None:
    assert WebSearchBudget(per_day=1).provider == "tavily", "no provider in the yaml means Tavily, as before"
    assert WebSearchBudget(per_day=1).ladder() == ["tavily", "tinyfish", "keenable"]
    assert WebSearchBudget(per_day=1, provider="perplexity").ladder() == ["perplexity", "tavily", "tinyfish", "keenable"]
    assert WebSearchBudget(per_day=1, provider="exa").ladder() == ["exa", "tavily", "tinyfish", "keenable"]
    assert WebSearchBudget(per_day=1, provider="tinyfish").ladder() == ["tinyfish", "tavily", "keenable"]
    assert WebSearchBudget(per_day=1, provider="keenable").ladder() == ["keenable", "tavily", "tinyfish"]
    for p in SEARCH_PROVIDERS:
        ladder = WebSearchBudget(per_day=1, provider=p).ladder()
        assert ladder[0] == p and len(ladder) == len(set(ladder))
    with pytest.raises(ValueError):
        WebSearchBudget(per_day=1, provider="google")


def test_a_yaml_without_provider_still_parses_to_tavily() -> None:
    spec = PersonaSpec.model_validate({
        "code": "TST-01", "archetype": "x", "subtype": "y", "model": "anthropic:claude-haiku-5-5",
        "wallet": {"initial_cash_usd": 100}, "tools": {"web_search": {"per_day": 1, "topic": "news"}},
    })
    assert spec.tools.web_search.provider == "tavily"


def test_the_crowd_v2_searchers_carry_the_owners_assignment() -> None:
    found = {h.spec.code: h.spec.tools.web_search.provider for h in homes.load_population_homes("crowd-v2")
             if h.spec.tools and h.spec.tools.web_search}
    assert found == OWNER_CHOICE


def _searcher(treg, tavily=None):
    """The live searcher with Perplexity answered by the fake, as the direct API would."""
    return make_searcher(treg=treg, tavily=tavily,
                         perplexity=lambda q, s, e, n: treg.news_search("perplexity", q, s, e, n))


async def test_the_searcher_walks_the_persons_ladder_and_records_cost_and_source() -> None:
    # Perplexity is down, Tavily is down, TinyFish has one item.
    treg = FakeTreg({"perplexity": None, "tinyfish": [(15,)], "keenable": [(16,)]},
                    cost_micro={"tinyfish": 2000, "keenable": 4000})
    tavily = FakeTavily(RuntimeError("432 plan limit"))
    answer = await _searcher(treg, tavily)("Bitcoin ETF outflows October 16 2026", "finance",
                                           ["perplexity", "tavily", "tinyfish", "keenable"], DAY)
    assert [c[0] for c in treg.calls] == ["perplexity", "tinyfish"], "stops at the first usable rung"
    assert tavily.calls == [{"query": "Bitcoin ETF outflows October 16 2026", "search_depth": "basic",
                             "topic": "finance", "max_results": SEARCH_ASK}], "Tavily keeps today's basic search"
    assert treg.calls[0][1] == treg.calls[1][1] == "Bitcoin ETF outflows October 16 2026", \
        "every provider gets the person's query exactly as written, never shortened"
    assert treg.calls[0][2:4] == (date(2026, 10, 10), DAY), "a week up to the close"
    assert answer.provider == "tinyfish" and answer.rungs_tried == ["perplexity", "tavily"]
    assert answer.cost_usd == pytest.approx(0.002), "the cost is what the rungs really charged"


async def test_an_answer_with_only_undated_or_old_results_is_used_not_skipped() -> None:
    treg = FakeTreg({"perplexity": [None, (2,)], "keenable": [(16,)]})
    answer = await _searcher(treg)("bitcoin", "news", ["perplexity", "keenable"], DAY)
    assert [c[0] for c in treg.calls] == ["perplexity"] and answer.provider == "perplexity"
    assert len(answer.results) == 2


async def test_the_default_person_searches_tavily_first_and_every_result_keeps_its_date() -> None:
    treg = FakeTreg({})
    tavily = FakeTavily([
        {"title": "A", "url": "u1", "published_date": "Thu, 15 Oct 2026 09:00:00 GMT", "content": "a"},
        {"title": "B", "url": "u2", "published_date": "Sat, 17 Oct 2026 00:30:00 GMT", "content": "b"},
        {"title": "C", "url": "u3", "content": "c"},
    ])
    answer = await _searcher(treg, tavily)("bitcoin", "news", WebSearchBudget(per_day=1).ladder(), DAY)
    assert treg.calls == [] and answer.provider == "tavily" and answer.cost_usd == 0.0
    kept = label_search_results(answer.results)
    assert [(k["title"], k["published_date"][:10] if k["published_date"][0].isdigit() else k["published_date"]) for k in kept] == [
        ("A", "2026-10-15"), ("B", "2026-10-17"), ("C", "date unknown")], "nothing is dropped; RFC 2822 dates are read"


async def test_no_usable_rung_shows_the_best_answer_and_never_raises() -> None:
    treg = FakeTreg({"exa": None, "tinyfish": None, "keenable": None})
    answer = await make_searcher(treg=treg, tavily=None)("x", "news", ["exa", "tavily", "tinyfish", "keenable"], DAY)
    assert [c[0] for c in treg.calls] == ["exa", "tinyfish", "keenable"], "a missing Tavily key leaves its rung out"
    assert answer.provider is None and answer.results == [] and answer.rungs_tried == ["exa", "tinyfish", "keenable"]
    assert await make_searcher(perplexity=lambda *a: None)("x", "news", ["tavily"], DAY) == SearchAnswer()


def test_every_treg_item_is_kept_with_its_date_or_date_unknown() -> None:
    items = [
        TregItem(provider="exa", title="before", url="u1", published_at=_at(16, 23), snippet="kept"),
        TregItem(provider="exa", title="after", url="u2", published_at=_at(17, 0), snippet="after the close"),
        TregItem(provider="exa", title="undated", url="u3", snippet="no date"),
        TregItem(provider="exa", title="text only", url="u4", published_at=_at(10), text="full text"),
    ]
    kept = label_search_results([treg_item_result(i) for i in items])
    assert [k["title"] for k in kept] == ["before", "after", "undated", "text only"]
    assert kept[0]["published_date"] == "2026-10-16T23:00:00+00:00" and kept[2]["published_date"] == "date unknown"
    assert kept[3]["snippet"] == "full text"
    json.dumps(kept, ensure_ascii=False)   # stored as the tool result: plain JSON


async def test_the_runner_records_provider_and_cost_and_a_replay_never_searches() -> None:
    treg = FakeTreg({"keenable": [(16,), (14,)]}, cost_micro={"keenable": 4000})
    tools = Tools(web_search={"per_day": 1, "topic": "news", "provider": "keenable"})
    snap = dict(day=DAY, digest=None, prices=[], my_days=[], feed=None, tools=tools)
    live = ToolRunner(ToolSnapshot(**snap, live=True, searcher=make_searcher(treg=treg, tavily=FakeTavily([]))), "CAUT-06")
    out = json.loads(await live.call("web_search", {"query": "bitcoin"}))
    row = live.calls[-1]
    assert len(out) == 2 and row.provider == "keenable" and row.cost_usd == pytest.approx(0.004) and row.n_results == 2

    replay_treg = FakeTreg({"keenable": [(16,)]})
    replay = ToolRunner(ToolSnapshot(**snap, live=False, searcher=make_searcher(treg=replay_treg),
                                     stored_searches={"bitcoin": out}), "CAUT-06")
    assert json.loads(await replay.call("web_search", {"query": "Bitcoin"})) == out
    assert replay_treg.calls == [] and replay.calls[-1].cost_usd == 0.0


def test_perplexity_search_request_and_dates() -> None:
    method, endpoint, params, body = news_request("perplexity", "bitcoin etf", DAY, DAY, max_results=10)
    assert (method, endpoint, params) == ("POST", "perplexity.web.search", None)
    assert body == {"query": "bitcoin etf", "search_type": "web", "max_results": 10}, "the catalog row has no date filter"
    items = normalize_perplexity({"results": [
        {"title": "t", "url": "u", "snippet": "s", "date": "2026-10-15", "last_updated": "2026-10-18"},
        {"title": "t2", "url": "u2", "snippet": "s2", "last_updated": "2026-10-15"},
    ]}, _at(18))
    assert items[0].published_at == datetime(2026, 10, 15, tzinfo=timezone.utc)
    assert items[1].published_at is None, "an update date is not a publication date"


def test_perplexity_is_asked_with_a_publication_date_filter() -> None:
    body = search_body("bitcoin etf", date(2026, 10, 10), DAY, 10)
    assert body == {"query": "bitcoin etf", "max_results": 10, "search_after_date_filter": "10/09/2026",
                    "search_before_date_filter": "10/17/2026"}, "a day wider on each side; MM/DD/YYYY"


async def test_an_x_searcher_reads_posts_tikhub_first_then_anyapi() -> None:
    class FakeX:
        def __init__(self, answers: dict[str, int]) -> None:
            self.answers, self.calls = answers, []

        async def x_search(self, query, since, until, provider="anyapi", limit=20, ranking="Latest") -> TregSearch:
            self.calls.append((provider, query, since, until, ranking))
            n = self.answers.get(provider, 0)
            items = [TregItem(provider=provider, title="", url=f"https://x.com/a/status/{i}", text=f"post {i}",
                              published_at=_at(16, 9).isoformat()) for i in range(n)]
            return TregSearch(call=TregCall(endpoint_id=provider, status_code=200), items=items)

    assert WebSearchBudget(per_day=1, provider="x").ladder() == ["x", "tavily", "tinyfish", "keenable"]
    treg = FakeX({"tikhub": 0, "anyapi": 4})
    answer = await make_searcher(treg=treg)("why is bitcoin dropping", "news", ["x"], DAY)
    assert [c[0] for c in treg.calls] == ["tikhub", "anyapi"], "TikHub first; AnyAPI when TikHub has nothing"
    assert treg.calls[0][2:] == (DAY, DAY + timedelta(days=1), "Latest"), "a past day: that whole day"
    today = datetime.now(timezone.utc).date()
    await make_searcher(treg=treg)("why is bitcoin dropping", "news", ["x"], today)
    assert treg.calls[-1][2:4] == (today - timedelta(days=1), today), "a wake-up today: yesterday, the last ended day"
    assert answer.provider == "x_anyapi" and len(answer.results) == 4


def test_the_fomo_and_panic_people_search_x_once_a_day() -> None:
    found = {h.spec.code: h.spec.tools.web_search for h in homes.load_population_homes("crowd-v3")
             if h.spec.tools and h.spec.tools.web_search}
    social = {c: b for c, b in found.items() if c.startswith(("FOMO-", "PANIC-"))}
    assert len(social) == 12 and all(b.provider == "x" and b.per_day == 1 for b in social.values())
    assert {c: b.provider for c, b in found.items() if c in OWNER_CHOICE} == OWNER_CHOICE, "the others keep their sources"
