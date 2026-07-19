"""Central AI configuration hub — single source of truth for all LLM service configs.

Import AI_SETTINGS everywhere instead of hardcoding models/prompts in services.

Usage:
    from ai.config.ai_settings import AI_SETTINGS
    config = AI_SETTINGS.SENTIMENT_SERVICE_CONFIG
"""
from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field

from ai.prompts.crypto.news_prompt import NEWS_SYSTEM_PROMPT
from ai.prompts.crypto.newspaper_query_prompt import NEWSPAPER_QUERY_SYSTEM_PROMPT
from ai.prompts.crypto.report_writer_prompt import REPORT_WRITER_SYSTEM_PROMPT
from ai.prompts.crypto.sentiment_prompt import SENTIMENT_SYSTEM_PROMPT
from ai.prompts.simulation.scenario_prompt import SCENARIO_GENERATOR_SYSTEM_PROMPT
from ai.prompts.simulation.market_maker_prompt import MARKET_MAKER_SYSTEM_PROMPT
from ai.prompts.simulation.game_theory_prompt import GAME_THEORY_SYSTEM_PROMPT
from core.llm.enums import OpenAIModelEnums, PerplexityModelEnums
from core.llm.interfaces import IChatCompletionModel


class LLMModelServiceConfig(BaseModel):
    """Configuration for a single LLM-backed service."""

    service: IChatCompletionModel
    system_prompt: str
    model: str
    max_tokens: int
    response_format: Any = None

    model_config = {"arbitrary_types_allowed": True}


class AISettings(BaseModel):
    """Singleton config loaded once at import time."""

    # Global limits
    # Max simultaneous LLM calls per batched fan-out (news / sentiment days)
    LLM_CONCURRENCY_LIMIT: int = 7

    NEWS_SERVICE_CONFIG: LLMModelServiceConfig = Field(
        default_factory=lambda: LLMModelServiceConfig(
            service=_make_perplexity(),
            system_prompt=NEWS_SYSTEM_PROMPT,
            model=PerplexityModelEnums.SONAR,
            max_tokens=6000,
            response_format=None,
        )
    )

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
            max_tokens=2000,
            response_format={"type": "json_object"},
        )
    )

    # ── Simulation layer configs ─────────────────────────────────────────────
    PERSONALITY_AGENT_CONFIG: LLMModelServiceConfig = Field(
        default_factory=lambda: LLMModelServiceConfig(
            service=_make_openai(),
            system_prompt="",  # overridden per personality type in FinancialPersonalityAgent
            model=OpenAIModelEnums.GPT_5_MINI_ALIAS,
            max_tokens=1000,
            response_format={"type": "json_object"},
        )
    )

    SCENARIO_GENERATOR_CONFIG: LLMModelServiceConfig = Field(
        default_factory=lambda: LLMModelServiceConfig(
            service=_make_openai(),
            system_prompt=SCENARIO_GENERATOR_SYSTEM_PROMPT,
            model=OpenAIModelEnums.GPT_5_MINI_ALIAS,
            max_tokens=8000,
            response_format={"type": "json_object"},
        )
    )

    MARKET_MAKER_CONFIG: LLMModelServiceConfig = Field(
        default_factory=lambda: LLMModelServiceConfig(
            service=_make_openai(),
            system_prompt=MARKET_MAKER_SYSTEM_PROMPT,
            model=OpenAIModelEnums.GPT_5_MINI_ALIAS,
            max_tokens=8000,
            response_format={"type": "json_object"},
        )
    )

    GAME_THEORY_CONFIG: LLMModelServiceConfig = Field(
        default_factory=lambda: LLMModelServiceConfig(
            service=_make_openai(),
            system_prompt=GAME_THEORY_SYSTEM_PROMPT,
            model=OpenAIModelEnums.GPT_5_MINI_ALIAS,
            max_tokens=8000,
            response_format={"type": "json_object"},
        )
    )

    model_config = {"arbitrary_types_allowed": True}


# ── Factory helpers (lazy imports to avoid circular deps) ────────────────────

def _make_perplexity():
    from infra.llm.perplexity_service import PerplexityService
    return PerplexityService()


def _make_openai():
    from infra.llm.openai_service import OpenAIService
    return OpenAIService()


# Instantiate once — import this everywhere
AI_SETTINGS = AISettings()
