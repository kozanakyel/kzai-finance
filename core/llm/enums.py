"""Model enums used by LLM service implementations."""

from __future__ import annotations

from enum import StrEnum


class OpenAIModelEnums(StrEnum):
    GPT_5 = "gpt-5"
    GPT_5_2 = "gpt-5.2"
    GPT_5_MINI_ALIAS = "gpt-5-mini"
    GPT_5_NANO_ALIAS = "gpt-5-nano"
    GPT_5_MINI = "gpt-5-mini-2025-08-07"
    GPT_5_NANO = "gpt-5-nano-2025-08-07"
    GPT_5_2_SNAPSHOT = "gpt-5.2-2025-12-11"


class PerplexityModelEnums(StrEnum):
    SONAR = "sonar"
    SONAR_PRO = "sonar-pro"


class ClaudeModelEnums(StrEnum):
    SONNET = "claude-3-5-sonnet-latest"
    OPUS = "claude-3-opus-latest"
