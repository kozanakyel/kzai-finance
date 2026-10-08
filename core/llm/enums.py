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


class ClaudeModelEnums(StrEnum):
    # Exact Messages API ids, no date suffix. Both run adaptive thinking by default and
    # reject non-default temperature; effort ('low'…'max') is the one depth control.
    HAIKU_5_5 = "claude-haiku-5-5"
    SONNET_5_5 = "claude-sonnet-5-5"


class GroqModelEnums(StrEnum):
    # DEPRECATED 2026-08-16: Groq retired both Llama models for non-enterprise
    # accounts (404 "does not exist or you do not have access"). Kept as names so
    # old code paths fail loudly at the API rather than at import; do not use.
    LLAMA_3_1_8B = "llama-3.1-8b-instant"
    LLAMA_3_3_70B = "llama-3.3-70b-versatile"
    # Preview text models (Groq warns preview models may be withdrawn at short notice)
    QWEN_3_6_27B = "qwen/qwen3.6-27b"
    QWEN_3_8_27B = "qwen/qwen3.8-27b"
    # OpenAI OSS on Groq
    GPT_OSS_20B = "openai/gpt-oss-20b"
    GPT_OSS_120B = "openai/gpt-oss-120b"
    # Agentic systems — DEPRECATED 2026-09-22: both return 404 "does not exist or
    # you do not have access" and neither is listed by GET /models any more. The
    # newspaper's regulatory_political section (their only route) was lost that
    # day; see ai/agents/newspaper_agent.py. Kept as names, do not use.
    COMPOUND = "groq/compound"
    COMPOUND_MINI = "groq/compound-mini"
    # Vision (preview)
    LLAMA_4_SCOUT = "meta-llama/llama-4-scout-17b-16e-instruct"
    # Reasoning
    QWEN3_32B = "qwen/qwen3-32b"
