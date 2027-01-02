"""One text request per configured route. No agent tools, SDK retry or implicit desk fallback."""
from __future__ import annotations

from functools import lru_cache

from anthropic import AsyncAnthropic
from pydantic_ai.direct import model_request
from pydantic_ai.messages import ModelRequest, SystemPromptPart, UserPromptPart
from pydantic_ai.models import Model
from pydantic_ai.models.anthropic import AnthropicModel
from pydantic_ai.providers.anthropic import AnthropicProvider

from app.config.settings import settings
from app.infra.llm.models import _chain_member, _has_key, model_table


def routes() -> list[str]:
    return [key for key in model_table()["night_note"] if _has_key(key)]


@lru_cache
def _model(key: str) -> Model:
    provider, name = key.split(":", 1)
    if provider == "anthropic":
        client = AsyncAnthropic(api_key=settings.anthropic_api_key, max_retries=0, open_telemetry=False)
        return AnthropicModel(name, provider=AnthropicProvider(anthropic_client=client))
    if provider == "deepseek":
        return _chain_member(key)
    raise ValueError("Unexpected night note provider")


async def request(key: str, instructions: str, data: str) -> str:
    options = {"max_tokens": 16000}
    if key.startswith("deepseek:"):
        # It thinks for 9,000 to 16,000 tokens and over a minute here, sometimes leaving no room for text.
        options["extra_body"] = {"thinking": {"type": "disabled"}}
    response = await model_request(
        _model(key), [ModelRequest(parts=[SystemPromptPart(instructions), UserPromptPart(data)])],
        model_settings=options, instrument=False,
    )
    return response.text or ""
