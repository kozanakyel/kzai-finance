"""Step 3: a small agent reads the question and returns a typed ``Classification``:
its language, its type, whether the desk can answer it, and, for a question that asks for
advice, the same question reframed as a mirror question."""
from __future__ import annotations

from functools import lru_cache

from pydantic_ai import Agent

from desk.agents.prompts import prompt
from desk.config.settings import settings
from desk.infra.llm.models import RunCost, build_model, usage_of
from desk.infra.tracing import report_generation, trace
from desk.report.draft import Classification


@lru_cache
def classifier_agent() -> Agent[None, Classification]:
    return Agent(build_model(settings.classifier_model), output_type=Classification, instructions=prompt("classifier"),
                 name="classifier", retries=2)


async def classify(question: str, cost: RunCost | None = None) -> Classification:
    async with trace("classify", run_type="llm", inputs={"question": question}) as span:
        result = await classifier_agent().run(f"The question:\n\n{question}")
        usage = usage_of(result)
        usd = (cost or RunCost()).add_run("classifier", settings.classifier_model, usage)
        report_generation(settings.classifier_model.split(":", 1)[1],
                          {"input": usage.input_tokens or 0, "output": usage.output_tokens or 0}, usd)
        span.set(outputs=result.output.model_dump())
        return result.output
