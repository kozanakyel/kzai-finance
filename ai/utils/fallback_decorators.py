"""LLM fallback decorator — retries with an alternate provider on failure.

Usage:
    from ai.utils.fallback_decorators import with_llm_fallback
    from infra.llm.openai_service import OpenAIService
    from core.llm.enums import OpenAIModelEnums

    class MyService:
        @with_llm_fallback(OpenAIService, OpenAIModelEnums.GPT_5_MINI_ALIAS)
        async def execute(self, prompt: str) -> MyResponse:
            ...

The decorator expects `self` to have a `.config` attribute of type
`LLMModelServiceConfig` with a mutable `.service` field.
"""
from __future__ import annotations

import functools
import logging
from typing import Any, Callable, Type

logger = logging.getLogger("juve.fallback")


def with_llm_fallback(
    fallback_service_cls: Type,
    fallback_model: str,
    fallback_format: Any = None,
) -> Callable:
    """Decorator: on any exception, swap the LLM service and retry once."""

    def decorator(fn: Callable) -> Callable:
        @functools.wraps(fn)
        async def wrapper(self, *args, **kwargs):
            try:
                return await fn(self, *args, **kwargs)
            except Exception as primary_exc:
                logger.warning(
                    "Primary LLM call failed (%s), retrying with %s",
                    primary_exc,
                    fallback_service_cls.__name__,
                )
                # Swap the service in the config temporarily
                original_service = self.config.service
                original_model = self.config.model
                original_format = self.config.response_format
                try:
                    self.config.service = fallback_service_cls()
                    self.config.model = fallback_model
                    if fallback_format is not None:
                        self.config.response_format = fallback_format
                    return await fn(self, *args, **kwargs)
                except Exception as fallback_exc:
                    logger.error("Fallback LLM call also failed: %s", fallback_exc)
                    raise fallback_exc
                finally:
                    self.config.service = original_service
                    self.config.model = original_model
                    self.config.response_format = original_format

        return wrapper

    return decorator
