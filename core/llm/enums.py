"""Model enums used by LLM service implementations."""
from __future__ import annotations

from enum import StrEnum


class OpenAIModelEnums(StrEnum):
    GPT_4O = "gpt-4o"
    GPT_4O_MINI = "gpt-4o-mini"


class PerplexityModelEnums(StrEnum):
    SONAR = "sonar"
    SONAR_PRO = "sonar-pro"


class ClaudeModelEnums(StrEnum):
    SONNET = "claude-3-5-sonnet-latest"
    OPUS = "claude-3-opus-latest"

