"""The newspaper sentiment prompt names the asset it scores; the agent passes it. No model calls."""
import json
from datetime import date

from app.config.ai_settings import AI_SETTINGS
from app.market.models import NewsItem
from app.market.sentiment.newspaper_sentiment_prompt import (
    NEWSPAPER_SENTIMENT_SYSTEM_PROMPT,
    build_newspaper_sentiment_prompt,
)
from app.market.sentiment.sentiment_agent import SentimentAgent
from app.market.sentiment.sentiment_response import SentimentResponse


def test_the_user_prompt_carries_asset_symbol_and_text() -> None:
    prompt = json.loads(build_newspaper_sentiment_prompt("ETH", "ETHUSDT", "MARKET_ANALYSIS | ETH ETFs +$120M — güçlü"))
    assert prompt == {"asset": "ETH", "symbol": "ETHUSDT", "news_text": "MARKET_ANALYSIS | ETH ETFs +$120M — güçlü"}


def test_the_system_prompt_is_asset_neutral_and_is_the_configured_one() -> None:
    assert AI_SETTINGS.SENTIMENT_SERVICE_CONFIG.system_prompt == NEWSPAPER_SENTIMENT_SYSTEM_PROMPT
    # Bitcoin appears only as the stored field name; the rules and examples speak of "the asset".
    assert "itcoin" not in NEWSPAPER_SENTIMENT_SYSTEM_PROMPT.replace("asset_score", "")
    for field in SentimentResponse.model_fields:
        assert f'"{field}"' in NEWSPAPER_SENTIMENT_SYSTEM_PROMPT


class _Recorder:
    """Stands in for SentimentLLMService and keeps the prompt it was given."""

    def __init__(self) -> None:
        self.prompts: list[str] = []

    async def execute(self, prompt: str) -> SentimentResponse:
        self.prompts.append(prompt)
        return SentimentResponse(overall_score=0.1, explanation="ok")


async def test_the_agent_sends_the_asset_of_its_symbol() -> None:
    rec = _Recorder()
    agent = SentimentAgent(sentiment_llm_service=rec, store=object())
    row = await agent._analyze_one(NewsItem(date=date(2026, 10, 17), content="MARKET_ANALYSIS | flows"), "ETHUSDT")
    assert json.loads(rec.prompts[0]) == {"asset": "ETH", "symbol": "ETHUSDT", "news_text": "MARKET_ANALYSIS | flows"}
    assert row.overall_sentiment == 0.1


def test_every_worked_example_is_strict_json_on_one_line_in_key_order() -> None:
    import re

    outputs = re.findall(r"^output:\n(\{.*\})$", NEWSPAPER_SENTIMENT_SYSTEM_PROMPT, re.M)
    assert len(outputs) == 4
    for text in outputs:
        data = json.loads(text)  # strict: a real line break inside a string would fail here
        assert list(data) == ["explanation", "politics_score", "fed_score", "trader_score", "asset_score", "overall_score"]
        SentimentResponse(**data)
        aspects = [data[k] for k in ("politics_score", "fed_score", "trader_score", "asset_score")]
        assert abs(data["overall_score"]) <= max(abs(a) for a in aspects), "overall never beyond the strongest aspect"
