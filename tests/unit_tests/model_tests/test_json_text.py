"""core.llm.json_text.parse_json_object: the JSON object out of a model's text answer.

Shapes taken from real answers: OpenAI JSON mode (bare), Claude with a ```json fence
(the 2026-10-18 digest trial, Haiku 5.5 at medium effort), and Claude with a sentence
around the object.
"""
import json

import pytest

from ai.services.crypto.sentiment_llm_service import SentimentLLMService
from ai.services.simulation.persona_decision_service import extract_json_object
from core.llm.json_text import parse_json_object

OBJ = {"overall_score": 0.32, "explanation": "Fed {pause} priced", "nested": {"a": [1, 2]}}
BARE = json.dumps(OBJ, ensure_ascii=False)


@pytest.mark.parametrize(
    "text",
    [
        BARE,
        f"  {BARE}\n",
        f"```json\n{BARE}\n```",
        f"```JSON\n{BARE}```",
        f"```\n{BARE}\n```",
        f"Here is the digest:\n```json\n{BARE}\n```\nLet me know if you need more.",
        f"Here is the JSON: {BARE}",
        f"{BARE}\n\nNote: scores are on a {{-1, 1}} scale.",
        f"I considered {{the macro}} first. {BARE} Done.",
    ],
)
def test_every_answer_shape_gives_the_same_object(text: str) -> None:
    assert parse_json_object(text) == OBJ


def test_non_ascii_text_survives() -> None:
    assert parse_json_object('```json\n{"note": "faiz kararı — €"}\n```') == {"note": "faiz kararı — €"}


@pytest.mark.parametrize("text", [None, "", "   ", "no json here", "[1, 2, 3]", "42", '{"a": ', "```json\n[1]\n```"])
def test_no_object_raises_value_error(text) -> None:
    with pytest.raises(ValueError):
        parse_json_object(text)


def test_persona_helper_keeps_its_contract() -> None:
    assert extract_json_object('x {"a":1} y') == '{"a":1}'
    assert json.loads(extract_json_object(f"{BARE} then {{x}}")) == OBJ  # the old greedy regex failed here
    assert extract_json_object("no json") == "no json"  # unchanged, so json.loads still raises


class _Reply:
    """A chat model that answers with fixed text, as the Anthropic adapter would."""

    def __init__(self, text: str) -> None:
        self.text = text

    async def create_chat_completion(self, **_kwargs) -> str:
        return self.text

    def get_last_usage(self):
        return None


async def test_sentiment_service_accepts_a_fenced_claude_answer() -> None:
    from ai.config.ai_settings import AI_SETTINGS

    scores = {"politics_score": 0.1, "fed_score": -0.2, "trader_score": 0.3, "bitcoin_score": 0.4,
              "overall_score": 0.2, "explanation": "test"}
    cfg = AI_SETTINGS.SENTIMENT_SERVICE_CONFIG.model_copy(update={"service": _Reply(f"```json\n{json.dumps(scores)}\n```")})
    result = await SentimentLLMService(cfg).execute(json.dumps({"news_text": "x"}, ensure_ascii=False))
    assert result.overall_score == pytest.approx(0.2) and result.fed_score == pytest.approx(-0.2)


def test_real_line_breaks_inside_a_string_are_accepted() -> None:
    # Haiku 5.5, newspaper sentiment, 2026-10-18: the explanation's lines as real newlines.
    raw = '{"explanation": "fed -: 25bp hike to 3.75%\u20134.00%\nskipped: price moves (price)",\n "overall_score": -0.4}'
    assert "\n" in raw.split('"overall_score"')[0]
    assert parse_json_object(raw) == {"explanation": "fed -: 25bp hike to 3.75%\u20134.00%\nskipped: price moves (price)", "overall_score": -0.4}
