"""No paid requests. Exercise the prompt, privacy boundary and failover independently of delivery."""
import json
from datetime import date

import pytest

from app.workflows.deterministic.daily_mail import editor

DAY = date(2026, 12, 30)
RAW = {"run": {"heads_buy": 4, "heads_sell": 0, "heads_hold": 34, "flow_ratio": .004,
               "verdict": "neutral"}, "people": [{"name": "PRIVATE", "outlook_tomorrow": "down"}],
       "messages": [{"body": "PRIVATE"}]}
HISTORY = [{"run": {"simulation_date": day, "verdict": "bearish"}}
           for day in ("2026-12-23", "2026-12-24", "2026-12-31")]
MARKETS = [("BTCUSDT", RAW, HISTORY, None), ("ETHUSDT", None, [], "Missing")]
EXAMPLES = editor.PROMPT.read_text().split("Example ")[1:]
VALID = json.dumps({"title": "BTC stayed in the neutral range",
                    "note": "BTC had {BTC.buyers} buyers at the close. The crowd stayed in the neutral range, "
                            "even though the previous recorded close showed net selling by the group."})


def test_three_examples_validate():
    assert len(EXAMPLES) == 3
    for example in EXAMPLES:
        data, answer = example.split("Input: ")[1].split("Output: ")
        copy = editor.validate(answer, json.loads(data))
        assert "{" not in copy.note


@pytest.mark.parametrize("invalid", ["bad json", "999", "{ETH.buyers}", "{BTC.unknown}", "<b>", "https://bad"])
def test_ungrounded_copy(invalid):
    with pytest.raises((ValueError, KeyError)):
        editor.validate(VALID.replace("{BTC.buyers}", invalid), editor.aggregates(DAY, MARKETS))


@pytest.mark.parametrize("scenario", ["primary", "timeout", "invalid", "all_failed", "no_data"])
async def test_single_request_and_fallback(monkeypatch, scenario):
    calls = []

    async def request(key, instructions, payload):
        calls.append(key)
        assert "PRIVATE" not in payload
        assert json.loads(payload)["BTC"]["prior"] == ["bearish"]
        assert "ETH" not in payload
        if scenario == "all_failed" or (scenario == "timeout" and key == "haiku"):
            raise TimeoutError
        if scenario == "invalid" and key == "haiku":
            return "invalid"
        return VALID

    monkeypatch.setattr(editor.night_note, "routes", lambda: ["haiku", "flash"])
    monkeypatch.setattr(editor.night_note, "request", request)
    result, source = await editor.write(DAY, MARKETS[1:] if scenario == "no_data" else MARKETS)
    if scenario == "no_data":
        assert not calls
    elif scenario == "primary":
        assert calls == ["haiku"]
    else:
        assert calls == ["haiku", "flash"]
    if scenario in ("no_data", "all_failed"):
        assert result is None and source == "template"
    else:
        assert source == calls[-1] and "4 buyers" in result.note


async def test_routes_have_no_implicit_agent_fallback(monkeypatch):
    from pydantic_ai.messages import ModelResponse, TextPart
    from app.config.settings import settings
    from app.infra.llm import night_note

    monkeypatch.setattr(settings, "anthropic_api_key", "test")
    monkeypatch.setattr(settings, "deepseek_api_key", "test")
    assert night_note.routes() == ["anthropic:claude-haiku-5-5", "deepseek:deepseek-flash"]
    calls = []

    async def fake(model, messages, **kwargs):
        assert kwargs["model_settings"]["max_tokens"] == 16000
        assert ("extra_body" in kwargs["model_settings"]) == (model.model_name == "deepseek-flash")  # no silent thinking
        calls.append(model.model_name)
        if len(calls) == 1:
            raise TimeoutError
        return ModelResponse(parts=[TextPart(VALID)])

    monkeypatch.setattr(night_note, "model_request", fake)
    try:
        result, source = await editor.write(DAY, MARKETS)
        assert result and source == "deepseek:deepseek-flash"
        assert calls == ["claude-haiku-5-5", "deepseek-flash"]
    finally:
        night_note._model.cache_clear()
