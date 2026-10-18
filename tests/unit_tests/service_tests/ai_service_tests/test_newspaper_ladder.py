"""The newspaper's per-section search ladders (2026-10-18): Tavily or Perplexity first, then
TinyFish with the short queries, Keenable and Exa through Treg, then Claude. Fakes only."""
from __future__ import annotations

from datetime import date, datetime, timezone
from types import SimpleNamespace

from ai.agents.newspaper_agent import NewspaperAgent
from ai.config.ai_settings import AI_SETTINGS
from core.llm.interfaces import WebSearchResult
from infra.services.treg_service import TregCall, TregItem, TregSearch

ARTICLE = "The SEC closed its comment window on the GENIUS Act rules; the CFTC opened a new docket. " * 5


class _Tavily:
    def __init__(self, results: list[dict] | None = None) -> None:
        self.results = results or []
        self.calls: list[dict] = []

    async def search(self, **kwargs):
        self.calls.append(kwargs)
        return SimpleNamespace(answer=None, results=self.results)


def _item(provider: str, url: str, published: str | None, text: str = ARTICLE) -> TregItem:
    when = datetime.fromisoformat(published).replace(tzinfo=timezone.utc) if published else None
    return TregItem(provider=provider, title=f"title {url}", url=url, published_at=when, snippet="s", text=text)


class _Treg:
    """``answers[provider]`` is a list of TregSearch, handed out one per call."""

    def __init__(self, answers: dict[str, list[TregSearch]]) -> None:
        self.answers = answers
        self.calls: list[tuple[str, str, date, date]] = []

    async def news_search(self, provider, query, start, end, **_kwargs):
        self.calls.append((provider, query, start, end))
        queue = self.answers.get(provider) or []
        if queue:
            return queue.pop(0)
        return TregSearch(call=TregCall(endpoint_id=provider, status_code=200, data={"results": []}))


def _found(provider: str, items: list[TregItem], status: int = 200, cost_micro: int = 0) -> TregSearch:
    return TregSearch(call=TregCall(endpoint_id=provider, status_code=status, cost_micro=cost_micro,
                                    error=None if status == 200 else "provider down"),
                      items=items if status == 200 else [])


class _Claude:
    def __init__(self) -> None:
        self.calls = 0

    async def create_web_search_response(self, **_kwargs) -> WebSearchResult:
        self.calls += 1
        return WebSearchResult(text="Claude found the regulatory news. " * 10, citations=[], n_searches=1)

    def get_last_usage(self):
        return {}


class _Perplexity:
    def __init__(self, fail: bool) -> None:
        self.fail = fail

    async def create_agent_response(self, **_kwargs):
        if self.fail:
            raise RuntimeError("429 Too Many Requests")
        return SimpleNamespace(text="ETF flows were -$82.4M on Oct 16. " * 10, results=[], model="m", cost_usd=0.003,
                               sources_block=lambda: "")


def _agent(tavily=None, treg=None, claude=None, perplexity=None) -> NewspaperAgent:
    cfg = AI_SETTINGS.NEWSPAPER_WEB_SEARCH_CONFIG.model_copy(update={"service": claude or _Claude()})
    return NewspaperAgent(query_service=object(), tavily_service=tavily or _Tavily(),
                          perplexity_service=perplexity or _Perplexity(fail=False), xai_service=object(),
                          web_search_config=cfg, treg_service=treg or _Treg({}))


async def test_a_usable_tavily_answer_never_reaches_treg():
    treg = _Treg({})
    tavily = _Tavily([{"title": "SEC", "url": "https://sec.gov/a", "content": ARTICLE}])
    result = await _agent(tavily=tavily, treg=treg)._search_regulatory("SEC CFTC", "regulatory_political", "2026-10-17", ["SEC"])
    assert result.source_name == "tavily_regulatory" and result.rungs_tried == []
    assert treg.calls == []


async def test_tinyfish_runs_every_short_query_and_keeps_only_dated_articles_in_the_window():
    treg = _Treg({"tinyfish": [
        _found("tinyfish", [_item("tinyfish", "https://a", "2026-10-17T09:00:00"),
                            _item("tinyfish", "https://b", "2026-10-16T09:00:00"),
                            _item("tinyfish", "https://old", "2026-10-01T09:00:00"),     # outside the window
                            _item("tinyfish", "https://undated", None)]),                # no date
        _found("tinyfish", [_item("tinyfish", "https://a/", "2026-10-17T09:00:00"),     # same article again
                            _item("tinyfish", "https://c", "2026-10-15T09:00:00")]),
        _found("tinyfish", [], status=429),
    ]})
    agent = _agent(treg=treg)
    result = await agent._search_technical("long query", "technical_trading", "2026-10-17",
                                           ["Bitcoin support resistance", "Bitcoin funding rate", "Bitcoin options"])
    # technical_trading's window is two days: 10-16 and 10-17. Only a and b are inside it.
    assert [c[0] for c in treg.calls] == ["tinyfish"] * 3 + ["keenable", "exa"]
    assert {c[1] for c in treg.calls[:3]} == {"Bitcoin support resistance", "Bitcoin funding rate", "Bitcoin options"}
    assert treg.calls[0][2:] == (date(2026, 10, 16), date(2026, 10, 17))
    assert result.source_name == "claude_web"                    # 2 dated articles < TREG_MIN_ITEMS, Keenable/Exa empty
    assert result.rungs_tried == ["tavily_technical", "tinyfish", "keenable", "exa"]


async def test_the_first_treg_rung_with_three_dated_articles_serves_the_section():
    dated = [_item("tinyfish", f"https://{i}", f"2026-10-17T0{i}:00:00") for i in range(1, 5)]
    treg = _Treg({"tinyfish": [_found("tinyfish", dated)]})
    claude = _Claude()
    result = await _agent(treg=treg, claude=claude)._search_macro("long", "macro_economic", "2026-10-17", ["Fed"])
    assert result.source_name == "tinyfish" and result.rungs_tried == ["tavily"]
    assert result.content.startswith("[primary tavily unusable")
    assert result.content.index("https://4") < result.content.index("https://1")     # newest first
    assert "Published: 2026-10-17T04:00:00+00:00" in result.content
    assert result.raw_data["n_results"] == 4 and result.raw_data["queries"] == ["Fed"]
    assert claude.calls == 0


async def test_a_failed_tinyfish_falls_to_keenable_and_records_the_cost():
    treg = _Treg({
        "tinyfish": [_found("tinyfish", [], status=429)],
        "keenable": [_found("keenable", [_item("keenable", f"https://k{i}", "2026-10-12T10:00:00") for i in range(3)],
                            cost_micro=4000)],
    })
    result = await _agent(treg=treg)._search_regulatory("SEC", "regulatory_political", "2026-10-17", ["SEC docket"])
    assert result.source_name == "keenable"
    assert result.rungs_tried == ["tavily_regulatory", "tinyfish"]
    assert "[fallback tinyfish unusable: [ERROR] tinyfish: 429 provider down]" in result.content
    assert result.raw_data["treg_cost_usd"] == 0.004
    assert result.raw_data["window"] == ["2026-10-11", "2026-10-17"]    # a week for regulatory


async def test_market_goes_perplexity_then_tavily_then_treg():
    tavily = _Tavily([{"title": "ETF", "url": "https://e", "content": ARTICLE}])
    result = await _agent(tavily=tavily, perplexity=_Perplexity(fail=True))._search_market(
        "Bitcoin ETF flows", "market_analysis", "2026-10-17", ["Bitcoin ETF flows"])
    assert result.source_name == "tavily_market" and result.rungs_tried == ["perplexity_market"]
    assert tavily.calls[0]["time_range"] == "day"


async def test_without_short_queries_tinyfish_gets_the_long_query_split():
    treg = _Treg({})
    await _agent(treg=treg, perplexity=_Perplexity(fail=True))._search_geopolitical(
        "Geopolitical events October 17 2026 US-China trade tensions sanctions Middle East conflict oil price shock",
        "geopolitical_global", "2026-10-17")
    tinyfish_queries = [c[1] for c in treg.calls if c[0] == "tinyfish"]
    assert tinyfish_queries == ["Geopolitical events US-China trade tensions sanctions", "Middle East conflict oil price shock"]


async def test_when_nothing_is_usable_the_longest_answer_is_kept():
    class _NoClaude(_Claude):
        async def create_web_search_response(self, **_kwargs):
            raise RuntimeError("overloaded")

    result = await _agent(claude=_NoClaude())._search_technical("q", "technical_trading", "2026-10-17", ["q"])
    assert result.content.startswith("[ERROR]") or result.content == "No results found."
    assert len(result.rungs_tried) == 4
