"""The newspaper's web-search fallback goes to Claude, and no OpenAI client is built. Fakes only."""
from types import SimpleNamespace

from app.config.ai_settings import AI_SETTINGS
from app.infra.llm.interfaces import WebSearchResult
from app.infra.services.treg_service import TregCall, TregSearch
from app.market.newspaper.newspaper_agent import NewspaperAgent


class _EmptyTavily:
    async def search(self, **_kwargs):
        return SimpleNamespace(answer=None, results=[])


class _EmptyTreg:
    """Every Treg rung answers 200 with nothing, so the ladder reaches Claude."""

    async def news_search(self, provider, query, start, end, **_kwargs):
        return TregSearch(call=TregCall(endpoint_id=provider, status_code=200, data={"results": []}))


class _FakeClaude:
    def __init__(self) -> None:
        self.calls: list[dict] = []

    async def create_web_search_response(self, **kwargs) -> WebSearchResult:
        self.calls.append(kwargs)
        text = "SEC denied a spot ETF filing on Oct 9; the CFTC proposed an opt-in framework. " * 4
        return WebSearchResult(text=text, citations=[{"url": "https://sec.gov/x", "title": "SEC order"}], n_searches=2)

    def get_last_usage(self):
        return {"input_tokens": 10, "output_tokens": 5}


def _agent(claude: _FakeClaude) -> NewspaperAgent:
    cfg = AI_SETTINGS.NEWSPAPER_WEB_SEARCH_CONFIG.model_copy(update={"service": claude})
    return NewspaperAgent(query_service=object(), tavily_service=_EmptyTavily(), perplexity_service=object(),
                          xai_service=object(), web_search_config=cfg, treg_service=_EmptyTreg())


async def test_an_unusable_primary_falls_back_to_claude_web_search() -> None:
    claude = _FakeClaude()
    agent = _agent(claude)
    result = await agent._search_regulatory("SEC crypto October 9 2026", "regulatory_political")
    assert result.source_name == "claude_web"
    assert result.content.startswith("[primary tavily_regulatory unusable")
    assert result.rungs_tried == ["tavily_regulatory", "tinyfish", "keenable", "exa"]
    assert "SEC order: https://sec.gov/x" in result.content
    assert result.raw_data == {"citations": [{"url": "https://sec.gov/x", "title": "SEC order"}], "n_searches": 2}
    call = claude.calls[0]
    assert (call["model"], call["reasoning_effort"]) == ("claude-haiku-5-5", "low")
    assert (call["tool_type"], call["max_uses"]) == (AI_SETTINGS.NEWSPAPER_WEB_SEARCH_TOOL, AI_SETTINGS.NEWSPAPER_WEB_SEARCH_MAX_USES)
    assert agent._openai_service is None, "no OpenAI client is built for the daily paper"


async def test_a_failed_claude_search_is_an_error_source_not_a_crash() -> None:
    class _Broken(_FakeClaude):
        async def create_web_search_response(self, **kwargs):
            raise RuntimeError("overloaded")

    result = await _agent(_Broken())._search_claude_web("q", "technical_trading")
    assert result.source_name == "claude_web" and result.content == "[ERROR] claude_web: overloaded"
