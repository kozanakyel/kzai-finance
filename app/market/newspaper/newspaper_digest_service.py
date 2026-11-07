"""AI service that distills raw newspaper sources into a per-theme digest."""

from __future__ import annotations

from app.market.newspaper.newspaper_digest import NewspaperDigest
from app.config.ai_settings import AI_SETTINGS, LLMModelServiceConfig
from app.shared.errors import ExternalAPIError
from app.infra.llm.json_text import parse_json_object
from app.shared.logger import get_logger
from app.infra.services.tracing import report_llm_usage, traceable

logger = get_logger("app.market.newspaper.newspaper_digest")


class NewspaperDigestService:
    """One JSON-mode call: raw source texts in, six nullable theme entries out."""

    def __init__(
        self,
        config: LLMModelServiceConfig | None = None,
    ) -> None:
        self.config = config or AI_SETTINGS.NEWSPAPER_DIGEST_CONFIG

    @traceable(
        run_type="llm",
        name="newspaper_digest",
        tags=["newspaper_digest"],
        metadata={"version": "1.0"},
    )
    async def execute(self, prompt: str) -> NewspaperDigest:
        """Distill the sources into a ``NewspaperDigest``.

        Args:
            prompt: ``json.dumps({"asset": str, "report_date": str,
                "sources": [{"category", "source_name", "content"}]}, ensure_ascii=False)``

        Raises ``ExternalAPIError`` on any failure — the daily-newspaper chain
        catches it and persists the raw paper with a ``distillation_failed``
        warning so a later call can retry from storage.
        """
        try:
            logger.info(
                {
                    "message": "distilling_newspaper",
                    "prompt_len": len(prompt),
                }
            )
            raw = await self.config.service.create_chat_completion(
                system_prompt=self.config.system_prompt,
                user_prompt=prompt,
                model=self.config.model,
                max_tokens=self.config.max_tokens,
                response_format=self.config.response_format,
                **({"reasoning_effort": self.config.reasoning_effort} if self.config.reasoning_effort else {}),
            )
            report_llm_usage(self.config.service, self.config.model)
            logger.info(
                {
                    "message": "execute_done",
                    "response": raw[:500],
                    "ai_service": "NewspaperDigestService",
                }
            )
            data = parse_json_object(raw)
            return NewspaperDigest(**data)
        except Exception as exc:
            raise ExternalAPIError(f"Newspaper distillation failed: {exc}") from exc
