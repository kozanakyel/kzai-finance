"""Central AI configuration hub — single source of truth for all LLM service configs.

Import AI_SETTINGS everywhere instead of hardcoding models/prompts in services.

Usage:
    from ai.config.ai_settings import AI_SETTINGS
    config = AI_SETTINGS.SENTIMENT_SERVICE_CONFIG
"""
from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field

from ai.prompts.crypto.newspaper_digest_prompt import NEWSPAPER_DIGEST_SYSTEM_PROMPT
from ai.prompts.crypto.newspaper_query_prompt import NEWSPAPER_QUERY_SYSTEM_PROMPT
from ai.prompts.crypto.report_writer_prompt import REPORT_WRITER_SYSTEM_PROMPT
from ai.prompts.crypto.sentiment_prompt import SENTIMENT_SYSTEM_PROMPT
from ai.prompts.simulation.scenario_prompt import SCENARIO_GENERATOR_SYSTEM_PROMPT
from ai.prompts.simulation.crowd_analyst_prompt import CROWD_ANALYST_SYSTEM_PROMPT
from ai.prompts.simulation.market_maker_prompt import MARKET_MAKER_SYSTEM_PROMPT
from ai.prompts.simulation.game_theory_prompt import GAME_THEORY_SYSTEM_PROMPT
from ai.prompts.reporting.customer_narrative_prompt import CUSTOMER_NARRATIVE_SYSTEM_PROMPT
from ai.prompts.reporting.weekly_review_prompt import WEEKLY_REVIEW_SYSTEM_PROMPT
from core.llm.enums import OpenAIModelEnums, PerplexityModelEnums
from core.llm.interfaces import IChatCompletionModel


class LLMModelServiceConfig(BaseModel):
    """Configuration for a single LLM-backed service."""

    service: IChatCompletionModel
    system_prompt: str
    model: str
    max_tokens: int
    response_format: Any = None
    # gpt-5 family only: 'minimal' | 'low' | 'medium' | 'high'. None = provider default.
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

    SENTIMENT_SERVICE_CONFIG: LLMModelServiceConfig = Field(
        default_factory=lambda: LLMModelServiceConfig(
            service=_make_openai(),
            system_prompt=SENTIMENT_SYSTEM_PROMPT,
            model=OpenAIModelEnums.GPT_5_MINI_ALIAS,
            max_tokens=24000,
            response_format={"type": "json_object"},
        )
    )

    REPORT_WRITER_CONFIG: LLMModelServiceConfig = Field(
        default_factory=lambda: LLMModelServiceConfig(
            service=_make_openai(),
            system_prompt=REPORT_WRITER_SYSTEM_PROMPT,
            model=OpenAIModelEnums.GPT_5_MINI_ALIAS,
            max_tokens=24000,
            response_format={"type": "json_object"},
        )
    )

    NEWSPAPER_QUERY_CONFIG: LLMModelServiceConfig = Field(
        default_factory=lambda: LLMModelServiceConfig(
            service=_make_openai(),
            system_prompt=NEWSPAPER_QUERY_SYSTEM_PROMPT,
            model=OpenAIModelEnums.GPT_5_MINI_ALIAS,
            max_tokens=MIN_COMPLETION_TOKENS,
            response_format={"type": "json_object"},
        )
    )

    # Plan 014: the one distillation call that turns the day's raw newspaper
    # sources into the per-theme digest the simulation context carries.
    NEWSPAPER_DIGEST_CONFIG: LLMModelServiceConfig = Field(
        default_factory=lambda: LLMModelServiceConfig(
            service=_make_openai(),
            system_prompt=NEWSPAPER_DIGEST_SYSTEM_PROMPT,
            model=OpenAIModelEnums.GPT_5_MINI_ALIAS,
            max_tokens=MIN_COMPLETION_TOKENS,
            response_format={"type": "json_object"},
        )
    )

    # ── Simulation layer configs ─────────────────────────────────────────────
    PERSONALITY_AGENT_CONFIG: LLMModelServiceConfig = Field(
        default_factory=lambda: LLMModelServiceConfig(
            service=_make_openai(),
            system_prompt="",  # overridden per personality type in FinancialPersonalityAgent
            model=OpenAIModelEnums.GPT_5_MINI_ALIAS,
            max_tokens=MIN_COMPLETION_TOKENS,
            response_format={"type": "json_object"},
        )
    )

    SCENARIO_GENERATOR_CONFIG: LLMModelServiceConfig = Field(
        default_factory=lambda: LLMModelServiceConfig(
            service=_make_openai(),
            system_prompt=SCENARIO_GENERATOR_SYSTEM_PROMPT,
            model=OpenAIModelEnums.GPT_5_MINI_ALIAS,
            max_tokens=MIN_COMPLETION_TOKENS,
            response_format={"type": "json_object"},
        )
    )

    MARKET_MAKER_CONFIG: LLMModelServiceConfig = Field(
        default_factory=lambda: LLMModelServiceConfig(
            service=_make_openai(),
            system_prompt=MARKET_MAKER_SYSTEM_PROMPT,
            model=OpenAIModelEnums.GPT_5_MINI_ALIAS,
            max_tokens=MIN_COMPLETION_TOKENS,
            response_format={"type": "json_object"},
        )
    )

    GAME_THEORY_CONFIG: LLMModelServiceConfig = Field(
        default_factory=lambda: LLMModelServiceConfig(
            service=_make_openai(),
            system_prompt=GAME_THEORY_SYSTEM_PROMPT,
            model=OpenAIModelEnums.GPT_5_MINI_ALIAS,
            max_tokens=MIN_COMPLETION_TOKENS,
            response_format={"type": "json_object"},
        )
    )

    # Plan 011: narrative prose for the customer behavioral report (EN canonical).
    CUSTOMER_NARRATIVE_CONFIG: LLMModelServiceConfig = Field(
        default_factory=lambda: LLMModelServiceConfig(
            service=_make_openai(),
            system_prompt=CUSTOMER_NARRATIVE_SYSTEM_PROMPT,
            model=OpenAIModelEnums.GPT_5_MINI_ALIAS,
            max_tokens=24000,
            response_format={"type": "json_object"},
        )
    )

    # Plan 013: weekly review prose — the financial-expert / game-theorist
    # weekly critique over the digest facts (EN canonical, 1 call/week).
    WEEKLY_REVIEW_CONFIG: LLMModelServiceConfig = Field(
        default_factory=lambda: LLMModelServiceConfig(
            service=_make_openai(),
            system_prompt=WEEKLY_REVIEW_SYSTEM_PROMPT,
            model=OpenAIModelEnums.GPT_5_MINI_ALIAS,
            max_tokens=24000,
            response_format={"type": "json_object"},
        )
    )

    # Plan 015 follow-up: the crowd analyst writes the daily note over the
    # ledger's numbers. It explains and never votes, so it gets a real writing
    # model at medium effort; ~$0.003/day.
    CROWD_ANALYST_CONFIG: LLMModelServiceConfig = Field(
        default_factory=lambda: LLMModelServiceConfig(
            service=_make_openai(),
            system_prompt=CROWD_ANALYST_SYSTEM_PROMPT,
            model=OpenAIModelEnums.GPT_5_MINI_ALIAS,
            max_tokens=MIN_COMPLETION_TOKENS,
            response_format={"type": "json_object"},
            reasoning_effort="medium",
        )
    )

    # ── Plan 015: persona model pool ─────────────────────────────────────────
    # Each persona is pinned to one pool entry (its `model_key`). Configs are minted
    # per agent by `persona_config()` so token usage is read per instance, not off
    # a shared client that 36 concurrent calls would race on. Measured 2026-09-17:
    # every entry returns correct JSON and the mechanically-correct trigger on real
    # days at these settings; gpt-5 at "minimal" effort does not.
    PERSONA_CALL_MAX_TOKENS: int = 3000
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
        if provider == "groq":
            # gpt-oss-20b is parsed from text: Groq's JSON validator rejected
            # valid answers from it under prompt ambiguity, the model itself did not.
            json_mode = model != "openai/gpt-oss-20b"
            return LLMModelServiceConfig(
                service=_make_groq(),
                system_prompt="",
                model=model,
                max_tokens=1200,
                response_format={"type": "json_object"} if json_mode else None,
            )
        raise ValueError(f"unknown persona model provider in {model_key!r}")

    model_config = {"arbitrary_types_allowed": True}


# ── Factory helpers (lazy imports to avoid circular deps) ────────────────────

def _make_perplexity():
    from infra.llm.perplexity_service import PerplexityService
    return PerplexityService()


def _make_openai():
    from infra.llm.openai_service import OpenAIService
    return OpenAIService()


def _make_groq():
    from infra.llm.groq_service import GroqService
    return GroqService()


# Instantiate once — import this everywhere
AI_SETTINGS = AISettings()
