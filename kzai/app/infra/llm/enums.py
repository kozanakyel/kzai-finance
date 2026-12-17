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


class XAIModelEnums(StrEnum):
    GROK_4 = "grok-4"
    GROK_4_20_REASONING = "grok-4.20-reasoning"
    GROK_4_20_REASONING_0309 = "grok-4.20-0309-reasoning"
    GROK_4_20_NON_REASONING = "grok-4.20-non-reasoning"
    GROK_4_20_NON_REASONING_0309 = "grok-4.20-0309-non-reasoning"
    GROK_4_1_FAST_REASONING = "grok-4-1-fast-reasoning"
    GROK_4_1_FAST_NON_REASONING = "grok-4-1-fast-non-reasoning"
    GROK_4_20_MULTI_AGENT = "grok-4.20-multi-agent"
    GROK_4_20_MULTI_AGENT_0309 = "grok-4.20-multi-agent-0309"


class RespanModelEnums(StrEnum):
    # Models Respan's catalog listed at $0 input and output on 2026-12-17. A free price can
    # end without notice (SubQ Savant is a "Preview"), so check the catalog before relying on it.
    SUBQ_SAVANT_1_4 = "subquadratic/subq-savant-1.4"
    GEMMA_4_31B = "google_gemini_ai/gemma-4-31b-it"
    GEMMA_4_26B = "google_gemini_ai/gemma-4-26b-a4b-it"
    GLM_4_7_FLASH = "zai/glm-4.7-flash"


class ClaudeModelEnums(StrEnum):
    # Exact Messages API ids, no date suffix. Both run adaptive thinking by default and
    # reject non-default temperature; effort ('low'…'max') is the one depth control.
    HAIKU_5_5 = "claude-haiku-5-5"
    SONNET_5_5 = "claude-sonnet-5-5"
