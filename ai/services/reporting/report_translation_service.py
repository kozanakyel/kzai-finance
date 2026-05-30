"""Post-processing translation service for daily financial reports."""

from __future__ import annotations

import json

from langsmith import traceable

from core.domain.reporting import (
    CitationEntry,
    DailyFinancialReport,
    ReportSection,
    RiskMatrixItem,
    ScenarioItem,
)
from infra.libs.logger import get_logger
from infra.llm.openai_service import OpenAIService

logger = get_logger("ai.services.reporting.translation")


class ReportTranslationService:
    """Translate a DailyFinancialReport's text content into a target language."""

    def __init__(self, openai_service: OpenAIService | None = None) -> None:
        self.openai_service = openai_service or OpenAIService()

    @traceable(
        run_type="llm",
        name="report_translation_service",
        tags=["report_translation"],
        metadata={"version": "1.0"},
    )
    async def execute(self, prompt: str) -> DailyFinancialReport:
        """Translate a DailyFinancialReport's narrative text into a target language.

        Args:
            prompt: ``json.dumps({"report": <DailyFinancialReport dict>,
                    "target_language": str}, ensure_ascii=False)``

        The ``report`` value must contain keys: sections, risk_matrix,
        scenarios, citations, plus all other DailyFinancialReport fields
        so that the original report can be reconstructed.
        """
        from ai.prompts.reporting.translation_prompt import (
            TRANSLATION_SYSTEM_PROMPT,
            build_translation_prompt,
        )

        params = json.loads(prompt)
        report = DailyFinancialReport(**params["report"])
        target_language = params["target_language"]

        payload = {
            "sections": {
                k: {"title": s.title, "content": s.content}
                for k, s in report.sections.items()
            },
            "risk_matrix": [
                {"risk": r.risk, "monitoring_signal": r.monitoring_signal}
                for r in report.risk_matrix
            ],
            "scenarios": [{"narrative": s.narrative} for s in report.scenarios],
            "citations": [{"title": c.title, "note": c.note} for c in report.citations],
        }

        try:
            raw = await self.openai_service.create_chat_completion(
                system_prompt=TRANSLATION_SYSTEM_PROMPT,
                user_prompt=build_translation_prompt(
                    json.dumps(payload, ensure_ascii=False, indent=2),
                    target_language,
                ),
                max_tokens=32000,
                response_format={"type": "json_object"},
            )
            logger.info({"message": "execute_done", "response": raw[:500], "ai_service": "ReportTranslationService"})
            translated = json.loads(raw)
        except Exception as exc:
            logger.warning(
                {
                    "message": "report_translation_failed",
                    "language": target_language,
                    "error": str(exc),
                }
            )
            return report

        # Rebuild sections
        new_sections = {}
        for k, s in report.sections.items():
            t = translated.get("sections", {}).get(k, {})
            new_sections[k] = ReportSection(
                key=s.key,
                title=t.get("title", s.title),
                content=t.get("content", s.content),
            )

        # Rebuild risk matrix
        new_risk = []
        for orig, t in zip(report.risk_matrix, translated.get("risk_matrix", [])):
            new_risk.append(
                RiskMatrixItem(
                    risk=t.get("risk", orig.risk),
                    likelihood=orig.likelihood,
                    impact=orig.impact,
                    monitoring_signal=t.get(
                        "monitoring_signal", orig.monitoring_signal
                    ),
                )
            )

        # Rebuild scenarios
        new_scenarios = []
        for orig, t in zip(report.scenarios, translated.get("scenarios", [])):
            new_scenarios.append(
                ScenarioItem(
                    name=orig.name,
                    price_target=orig.price_target,
                    probability=orig.probability,
                    narrative=t.get("narrative", orig.narrative),
                )
            )

        # Rebuild citations
        new_citations = []
        for orig, t in zip(report.citations, translated.get("citations", [])):
            new_citations.append(
                CitationEntry(
                    url=orig.url,
                    title=t.get("title", orig.title),
                    note=t.get("note", orig.note),
                    source=orig.source,
                )
            )

        return report.model_copy(
            update={
                "sections": new_sections,
                "risk_matrix": new_risk,
                "scenarios": new_scenarios,
                "citations": new_citations,
            }
        )
