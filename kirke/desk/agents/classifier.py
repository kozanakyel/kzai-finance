"""Step 3: a small agent reads the question and returns a typed ``Classification``:
its language, its type, whether the desk can answer it, and, for a question that asks for
advice, the same question reframed as a mirror question."""
from __future__ import annotations

from functools import lru_cache

from pydantic_ai import Agent

from desk.agents.prompts import prompt
from desk.config.settings import settings
from desk.infra.llm.models import RunCost, build_model, run_totals, usage_of
from desk.infra.tracing import trace
from desk.report.draft import Classification


@lru_cache
def classifier_agent() -> Agent[None, Classification]:
    return Agent(build_model(settings.classifier_model), output_type=Classification, instructions=prompt("classifier"),
                 name="classifier", retries=2)


async def classify(question: str, cost: RunCost | None = None) -> Classification:
    async with trace("classify", run_type="agent", inputs={"question": question}) as span:
        result = await classifier_agent().run(f"The question:\n\n{question}")
        usage = usage_of(result)
        usd = (cost or RunCost()).add_run("classifier", settings.classifier_model, usage)
        span.add_metadata(run_totals(settings.classifier_model, usage, usd))
        span.set(outputs=result.output.model_dump())
        return result.output
