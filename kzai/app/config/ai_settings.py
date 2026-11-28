"""Central AI configuration hub — single source of truth for all LLM service configs.

Import AI_SETTINGS everywhere instead of hardcoding models/prompts in services.

Usage:
    from app.config.ai_settings import AI_SETTINGS
    config = AI_SETTINGS.SENTIMENT_SERVICE_CONFIG
"""
from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field

from app.infra.llm.enums import ClaudeModelEnums
from app.infra.llm.interfaces import IChatCompletionModel
from app.market.sentiment.newspaper_sentiment_prompt import (
    NEWSPAPER_SENTIMENT_SYSTEM_PROMPT,
)


class LLMModelServiceConfig(BaseModel):
    """Configuration for a single LLM-backed service."""

    service: IChatCompletionModel
    system_prompt: str
    model: str
    max_tokens: int
    response_format: Any = None
    # 'minimal' | 'low' | 'medium' | 'high' (+ 'xhigh' | 'max' on Claude). The Anthropic adapter maps it
    # to output_config.effort ('minimal' -> 'low'); None = the provider's default.
    reasoning_effort: str | None = None

    model_config = {"arbitrary_types_allowed": True}


# On a reasoning model (the gpt-5 family), `max_completion_tokens` budgets the
# model's INTERNAL REASONING TOKENS AND THE VISIBLE OUTPUT TOGETHER. A budget sized
# for the JSON alone silently starves the reasoning: the model spends the whole
# allowance thinking, emits nothing, and the caller gets an empty string that dies
# at `json.loads` as "Expecting value: line 1 column 1 (char 0)".
#
# That is exactly what happened to the personality agents on 2026-07-19. Their
# budget was 1000, while a measured call spends ~1044 tokens (≈120 of them on the
# visible JSON, the rest on reasoning) — straddling the limit, so failures looked
# random and personality-specific when they were neither.
#
# Every config therefore sits at or above this floor. Reasoning cost is charged on
# use, not on the ceiling, so an unused allowance is free; a too-small one is a
# silent, intermittent failure.
MIN_COMPLETION_TOKENS = 10_000


class AISettings(BaseModel):
    """Singleton config loaded once at import time."""

    # Global limits
    # Max simultaneous LLM calls per batched fan-out (news / sentiment days)
    LLM_CONCURRENCY_LIMIT: int = 7

    # Claude since 2026-10-18 (was gpt-5-mini): measured on 10 stored days, each scored
    # twice. Sonnet 5.5 at medium effort was
    # the steadiest setup (run-to-run 0.033 against gpt-5-mini's 0.062 on the same
    # prompt), ~4 s and ~$0.015 a day. 16K is the non-streaming ceiling of the Anthropic
    # SDK (24K is refused without streaming); an answer uses ~1-2K.
    SENTIMENT_SERVICE_CONFIG: LLMModelServiceConfig = Field(
        default_factory=lambda: LLMModelServiceConfig(
            service=_make_anthropic(),
            system_prompt=NEWSPAPER_SENTIMENT_SYSTEM_PROMPT,
            model=ClaudeModelEnums.SONNET_5_5,
            max_tokens=16_000,
            response_format={"type": "json_object"},
            reasoning_effort="medium",
        )
    )

    # The newspaper's section writers (2026-11-09): one Haiku call per section over that
    # section's whole search pages, no length limit. The system prompt lives in
    # app/market/newspaper/writer.py. 16K is the non-streaming ceiling of the Anthropic SDK.
    # The editors are PydanticAI agents on the same model (app/market/newspaper/editor.py).
    NEWSPAPER_WRITER_CONFIG: LLMModelServiceConfig = Field(
        default_factory=lambda: LLMModelServiceConfig(
            service=_make_anthropic(),
            system_prompt="",
            model=ClaudeModelEnums.HAIKU_5_5,
            max_tokens=16_000,
            reasoning_effort="low",
        )
    )

    # Drafts a new person's card and voice from their persona.yaml.
    # One call per person, once; a human reviews the folder before it is synced.
    PERSONA_ONBOARD_CONFIG: LLMModelServiceConfig = Field(
        default_factory=lambda: LLMModelServiceConfig(
            service=_make_anthropic(),
            system_prompt="",  # the layered stack is assembled per person by the CLI
            model=ClaudeModelEnums.SONNET_5_5,  # prose a person reviews; Sonnet since 2026-10-18
            max_tokens=MIN_COMPLETION_TOKENS,
            response_format={"type": "json_object"},
            reasoning_effort="medium",
        )
    )

    # ── persona model pool ─────────────────────────────────────────
    # Each persona is pinned to one pool entry (its `model_key`). Configs are minted
    # per agent by `persona_config()` so token usage is read per instance, not off
    # a shared client that 36 concurrent calls would race on. Measured 2026-09-17:
    # every entry returns correct JSON and the mechanically-correct trigger on real
    # days at these settings; gpt-5 at "minimal" effort does not.
    # What one person may write in one call: a ceiling the API requires, not a target (only the
    # tokens written are billed). 10,000 since 2026-11-23 (owner: room to talk at length); a Claude
    # call gets twice this, because its thinking shares the cap with the answer.
    PERSONA_CALL_MAX_TOKENS: int = 10_000
    # At most this many people's Claude calls at once, in every round: decide, the wake-ups, the
    # evening talk, the Sunday reflection and the month note. On 2026-11-23 the Sunday reflection
    # sent 35 calls in the same second with no limit; Anthropic answered 10 of them with 429
    # (a burst after a quiet hour counts as a sharp rise) and they went to DeepSeek Flash. A rate
    # limit still gets one more Claude try, then DeepSeek Flash (``ClaudeWithBackup``).
    PERSONA_CONCURRENCY_LIMIT: int = 10

    def persona_config(self, model_key: str) -> LLMModelServiceConfig:
        provider, model = model_key.split(":", 1)
        if provider == "openai":
            return LLMModelServiceConfig(
                service=_make_openai(),
                system_prompt="",  # set per archetype by PersonaAgent
                model=model,
                max_tokens=self.PERSONA_CALL_MAX_TOKENS,
                response_format={"type": "json_object"},
                reasoning_effort="low",
            )
        if provider == "anthropic":
            # Thinking is on by default and shares the cap with the answer, hence twice
            # the budget; the answer is parsed from text (no JSON mode on this API).
            # Medium effort since 2026-11-27 (was low): Anthropic's guidance for Haiku 5.5 is that
            # low effort with a long system prompt stops early. On 13-26 Nov people used 1 of the
            # 27 web searches a day they could make and never opened price_history.
            return LLMModelServiceConfig(
                service=_make_anthropic(),
                system_prompt="",
                model=model,
                max_tokens=2 * self.PERSONA_CALL_MAX_TOKENS,
                reasoning_effort="medium",
            )
        # groq was removed on 2026-10-08; crowd-v1 folders and stored rows still name it.
        raise ValueError(f"unknown persona model provider in {model_key!r}")

    model_config = {"arbitrary_types_allowed": True}


# ── Factory helpers (lazy imports to avoid circular deps) ────────────────────

def _make_perplexity():
    from app.infra.llm.perplexity_service import PerplexityService
    return PerplexityService()


def _make_openai():
    from app.infra.llm.openai_service import OpenAIService
    return OpenAIService()


def _make_anthropic():
    # Every Claude config answers through DeepSeek Flash when Claude cannot (since
    # 2026-11-08): one more Claude try after a pause, then the backup.
    from app.infra.llm.fallback_service import ClaudeWithBackup
    return ClaudeWithBackup()


# Instantiate once — import this everywhere
AI_SETTINGS = AISettings()
