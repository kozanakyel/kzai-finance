"""What a person thinks on a night their stop sold for them. Asked after the day is stored.

A stop runs before anyone is asked, so on the night it fires nobody hears what its owner made
of the day. This module asks them too, once, with the prompt of any other night: what they
expect of tomorrow, what they plan, and what they would do now. Their wallet is the one from
before the sale, their stop reads "on" as it does every night, and nothing says it has fired.

The answer is an opinion, not an order, and it enters nothing:

* not the wallet, the flow, the market maker's book or the day's verdict: the stop's sale
  stays the day's order;
* not the journal, the feed, a DM, who follows whom, a standing order, a belief or a memory:
  the person does not know tomorrow that they were asked, and nobody else reads it;
* not the run's own cost, counts or warnings: each view carries its own cost.

It is stored apart, in ``persona_stop_views``. The order of events is the guard: the chain
calls this only once the run is stored, so there is nothing left for an answer to change. A
view that fails costs a log line. Live nights only, stops only (no targets, bands or
schedules). ``would_have_looked`` keeps the attention draw the person would have had, so
those who would have slept can be read apart. More in ``docs/stop-views.md``.
"""
from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from dataclasses import dataclass

from app.crowd.models import CrowdRunRecord
from app.crowd.paper import PaperDraw
from app.finance.models import WalletState
from app.people.agent import PersonaAgent, PersonaCallResult
from app.people.models import Persona, PersonaStopView
from app.people.tools import ToolRunner

STOP_RULE = "stop_loss"


@dataclass(frozen=True)
class StoppedPerson:
    """Someone whose stop fired tonight, with the wallet they held before it sold."""

    persona: Persona
    wallet: WalletState
    would_have_looked: bool


@dataclass(frozen=True)
class StopQuestion:
    """One person's call, ready to make: the same agent, message and tools as any other night."""

    agent: PersonaAgent
    payload: dict
    tools: ToolRunner


Prepare = Callable[[StoppedPerson, PaperDraw | None], StopQuestion]
Ask = Callable[[str, PersonaAgent, dict], Awaitable[PersonaCallResult]]


def _view(run: CrowdRunRecord, person: StoppedPerson, question: StopQuestion,
          result: PersonaCallResult, drawn: PaperDraw | None) -> PersonaStopView:
    decision = result.decision
    if drawn is not None:
        decision = decision.model_copy(update={"paper_opened": drawn.opened, "paper_opened_p": drawn.p_opened})
    calls = question.tools.calls
    return PersonaStopView(
        run_id=run.run_id, population_id=run.population_id, persona_code=person.persona.persona_code,
        symbol=run.symbol, simulation_date=run.simulation_date, archetype=person.persona.archetype,
        model=person.persona.model_key, rule=STOP_RULE, would_have_looked=person.would_have_looked,
        wallet=person.wallet, decision=decision, tool_calls=[c.model_dump(mode="json", include={
            "called_at", "tool", "arguments", "result", "ok", "n_results", "n_dropped_after_close", "cost_usd", "provider",
        }) for c in calls],
        input_hash=result.input_hash, latency_s=result.latency_s, tokens_in=result.tokens_in, tokens_out=result.tokens_out,
        cost_usd=round(result.cost_usd + sum(c.cost_usd for c in calls) + (drawn.cost_usd if drawn else 0.0), 6),
    )


async def ask_stop_views(
    run: CrowdRunRecord, stopped: list[StoppedPerson], papers: dict[str, PaperDraw], prepare: Prepare, ask: Ask,
    concurrency: int,
) -> list[PersonaStopView]:
    """One call per stopped person, side by side. ``run`` is the stored run they belong to; it is only read."""
    sem = asyncio.Semaphore(concurrency)

    async def one(person: StoppedPerson) -> PersonaStopView:
        code = person.persona.persona_code
        drawn = papers.get(code)
        question = prepare(person, drawn)
        try:
            async with sem:
                result = await ask(code, question.agent, question.payload)
        finally:
            await question.agent.aclose()
        return _view(run, person, question, result, drawn)

    return list(await asyncio.gather(*(one(p) for p in stopped)))


__all__ = ["STOP_RULE", "StopQuestion", "StoppedPerson", "ask_stop_views"]
