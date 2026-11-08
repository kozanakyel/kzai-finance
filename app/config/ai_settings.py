"""Central AI configuration hub — single source of truth for all LLM service configs.

Import AI_SETTINGS everywhere instead of hardcoding models/prompts in services.

Usage:
    from app.config.ai_settings import AI_SETTINGS
    config = AI_SETTINGS.SENTIMENT_SERVICE_CONFIG
"""
from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field

from app.crowd.analyst_prompt import CROWD_ANALYST_SYSTEM_PROMPT
from app.infra.llm.enums import ClaudeModelEnums
from app.infra.llm.interfaces import IChatCompletionModel
from app.market.newspaper.newspaper_digest_prompt import NEWSPAPER_DIGEST_SYSTEM_PROMPT
from app.market.newspaper.newspaper_query_prompt import NEWSPAPER_QUERY_SYSTEM_PROMPT
from app.market.newspaper.newspaper_search_prompt import (
    NEWSPAPER_RESEARCH_SYSTEM_PROMPT,
)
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

    # Haiku 5.5 at low effort since 2026-10-18 (was gpt-5-mini): all six queries on
    # 10 of 10 stored days, 1.7 s against 12 s. Higher effort measured no better.
    NEWSPAPER_QUERY_CONFIG: LLMModelServiceConfig = Field(
        default_factory=lambda: LLMModelServiceConfig(
            service=_make_anthropic(),
            system_prompt=NEWSPAPER_QUERY_SYSTEM_PROMPT,
            model=ClaudeModelEnums.HAIKU_5_5,
            max_tokens=MIN_COMPLETION_TOKENS,
            response_format={"type": "json_object"},
            reasoning_effort="low",
        )
    )

    # The one distillation call that turns the day's raw newspaper
    # sources into the per-theme digest the simulation context carries.
    # Haiku 5.5 at low effort since 2026-10-18 (was gpt-5-mini): 96.8% of its numbers
    # are in the sources (production's stored digests: 97.6%), 8.5 s against 21 s.
    # Sonnet was no more faithful at 17x the cost.
    NEWSPAPER_DIGEST_CONFIG: LLMModelServiceConfig = Field(
        default_factory=lambda: LLMModelServiceConfig(
            service=_make_anthropic(),
            system_prompt=NEWSPAPER_DIGEST_SYSTEM_PROMPT,
            model=ClaudeModelEnums.HAIKU_5_5,
            max_tokens=MIN_COMPLETION_TOKENS,
            response_format={"type": "json_object"},
            reasoning_effort="low",
        )
    )

    # The newspaper's web-search fallback (market_analysis, regulatory_political,
    # technical_trading when the primary source is unusable). Claude's server-side web
    # search since 2026-10-18 (was OpenAI web search on gpt-5-mini): on 9 stored queries
    # Haiku 5.5 low cited 15 sources an answer against 6, in 18 s against 43 s, at
    # $0.035 against $0.038 a query. Haiku takes only the basic tool version.
    NEWSPAPER_WEB_SEARCH_CONFIG: LLMModelServiceConfig = Field(
        default_factory=lambda: LLMModelServiceConfig(
            service=_make_anthropic(),
            system_prompt=NEWSPAPER_RESEARCH_SYSTEM_PROMPT,
            model=ClaudeModelEnums.HAIKU_5_5,
            max_tokens=16_000,
            reasoning_effort="low",
        )
    )
    NEWSPAPER_WEB_SEARCH_TOOL: str = "web_search_20250305"
    NEWSPAPER_WEB_SEARCH_MAX_USES: int = 3

    # The crowd analyst writes the daily note over the
    # ledger's numbers. It explains and never votes, so it gets a real writing
    # model at medium effort. Sonnet 5.5 since 2026-10-08 (was gpt-5-mini): measured
    # on the stored runs at ~1.2K output tokens, ~10 s, ~$0.024/day
    # (Claude model trial, 2026-10-08). The Anthropic adapter ignores
    # response_format; it stays for `analyst_config` on an OpenAI model.
    CROWD_ANALYST_CONFIG: LLMModelServiceConfig = Field(
        default_factory=lambda: LLMModelServiceConfig(
            service=_make_anthropic(),
            system_prompt=CROWD_ANALYST_SYSTEM_PROMPT,
            model=ClaudeModelEnums.SONNET_5_5,
            max_tokens=MIN_COMPLETION_TOKENS,
            response_format={"type": "json_object"},
            reasoning_effort="medium",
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
    PERSONA_CALL_MAX_TOKENS: int = 4000
    # Every person of a round at once (38 in crowd-v3). A rate limit gets one more Claude try,
    # then DeepSeek Flash (``ClaudeWithBackup``); there is no reason to queue people.
    PERSONA_CONCURRENCY_LIMIT: int = 20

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
            return LLMModelServiceConfig(
                service=_make_anthropic(),
                system_prompt="",
                model=model,
                max_tokens=2 * self.PERSONA_CALL_MAX_TOKENS,
                reasoning_effort="low",
            )
        # groq was removed on 2026-10-08; crowd-v1 folders and stored rows still name it.
        raise ValueError(f"unknown persona model provider in {model_key!r}")

    def analyst_config(self, model_key: str) -> LLMModelServiceConfig:
        """The crowd analyst on another ``provider:model`` (the model trial). The daily
        pipeline reads ``CROWD_ANALYST_CONFIG``; this only swaps service and model."""
        provider, model = model_key.split(":", 1)
        makers = {"openai": _make_openai, "anthropic": _make_anthropic}
        if provider not in makers:
            raise ValueError(f"unknown analyst model provider in {model_key!r}")
        return self.CROWD_ANALYST_CONFIG.model_copy(update={"service": makers[provider](), "model": model})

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
