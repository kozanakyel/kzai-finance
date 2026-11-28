"""The two rounds where people only talk: the evening group round and the Sunday reflection.

Words only. They produce ``persona_messages`` and ``persona_beliefs`` rows, never an order.
"""
from __future__ import annotations

import asyncio
import random
from datetime import date, timedelta

from app.config.ai_settings import AI_SETTINGS
from app.config.pricing import usage_cost
from app.people.agent import PersonaCallResult
from app.people.experience import experience_facts
from app.people.models import Persona, PersonaBelief, PersonaDayRecord, PersonMemory
from app.people.month_service import PersonaMonthService
from app.people.reflect_service import PersonaReflectService
from app.people.stack import (
    build_month_user_prompt,
    build_reflect_user_prompt,
    build_talk_user_prompt,
)
from app.people.talk_service import PersonaTalkService
from app.shared.logger import get_logger
from app.society.messages import group_members
from app.society.models import PersonaMessage
from app.society.seeds import seed_namespace

logger = get_logger("app.society.rounds")




def _me(p: Persona, stack) -> dict:
    """Who is talking. A person with a written life is not told their type, as in ``decide``."""
    if stack is not None and stack.life_written(p.persona_code):
        return {"code": p.persona_code}
    return {"code": p.persona_code, "archetype": p.archetype, "subtype": p.subtype}


def talk_service_factory(persona: Persona, stack) -> PersonaTalkService:
    """The ``talk`` service for one person: their decide model, the stack with the talk task.
    Module-level so hermetic tests replace it; the evening round is otherwise a paid call."""
    config = AI_SETTINGS.persona_config(persona.model_key)
    if persona.reasoning_effort:
        config = config.model_copy(update={"reasoning_effort": persona.reasoning_effort})
    return PersonaTalkService(config, stack.system_prompt(persona, task="talk"), model_key=persona.model_key)


async def evening_round(
    population_id: str,
    day: date,
    personas: list[Persona],
    judging: set[str],
    results: dict[str, PersonaCallResult],
    asleep: dict[str, PersonaCallResult],
    socials: dict,
    stack,
    messages: list[PersonaMessage],
    market: dict,
    warnings: list[str],
    service_factory=None,
    asset: dict | None = None,
) -> float:
    """After the close, every awake member of each group (in a seeded order) write one message each with the ``talk`` task. Words only; appended to
    ``messages`` as ``kind="group"`` for tomorrow's feed. Returns the estimated cost."""
    if not judging or stack is None:
        return 0.0
    by_code = {p.persona_code: p for p in personas}
    groups = group_members({c: socials.get(c) for c in judging})
    todays_posts = [m for m in messages if m.kind == "post"]
    sem = asyncio.Semaphore(AI_SETTINGS.PERSONA_CONCURRENCY_LIMIT)

    async def one_group(group: str, members: list[str]) -> tuple[list[PersonaMessage], float]:
        """One group's evening: its speakers in turn, each reading what the one before wrote."""
        said: list[PersonaMessage] = []
        cost = 0.0
        awake = [c for c in members if c in results and c not in asleep and not results[c].decision.is_fallback]
        rng = random.Random(f"{seed_namespace(population_id)}:{day.isoformat()}:{group}")
        speakers = rng.sample(awake, len(awake))   # everyone awake talks; the seed sets the order
        thread = [{"from": m.sender, "text": m.text, "when": "today" if m.kind == "post" else "yesterday"}
                  for m in todays_posts if m.sender in members]
        for code in speakers:
            p = by_code[code]
            decision = results[code].decision
            payload = {
                "me": _me(p, stack),
                "asset": asset,
                "group": {"name": group, "members": members},
                "thread": thread,
                "my_decision_today": {"action": decision.action.value, "read": decision.read,
                                      "read_note": decision.read_note, "journal": decision.journal},
                "market": market,
            }
            try:
                service = (service_factory or (lambda person: talk_service_factory(person, stack)))(p)
                async with sem:
                    reply = await service.execute(build_talk_user_prompt(payload))
                usage = service.last_usage() if hasattr(service, "last_usage") else {}
                cost += usage_cost(getattr(service, "answered_model", "") or p.model_key, usage)
                said.append(PersonaMessage(simulation_date=day, round="evening", sender=code, kind="group",
                                           recipient=group, text=reply.text))
                thread.append({"from": code, "text": reply.text, "when": "tonight"})
            except Exception as exc:  # noqa: BLE001 - a silent member is not a lost day
                logger.info({"message": "persona_talk_skipped", "persona": code, "group": group, "error": str(exc)[:160]})
        return said, cost

    # The groups talk at the same time; inside a group the speakers take turns. Messages are
    # appended in group order, so the stored day does not depend on which group finished first.
    done = await asyncio.gather(*(one_group(group, members) for group, members in groups.items()))
    cost = 0.0
    for said, group_cost in done:
        messages.extend(said)
        cost += group_cost
    return round(cost, 6)


def reflect_service_factory(persona: Persona, stack) -> PersonaReflectService:
    """The ``reflect`` service for one person. Module-level so hermetic tests replace it."""
    config = AI_SETTINGS.persona_config(persona.model_key)
    if persona.reasoning_effort:
        config = config.model_copy(update={"reasoning_effort": persona.reasoning_effort})
    return PersonaReflectService(config, stack.system_prompt(persona, task="reflect"), model_key=persona.model_key)


async def reflect_round(
    population_id: str,
    day: date,
    personas: list[Persona],
    judging: set[str],
    results: dict[str, PersonaCallResult],
    asleep: dict[str, PersonaCallResult],
    day_records: list[PersonaDayRecord],
    experience: dict[str, list[str]],
    beliefs_now: dict[str, list[PersonaBelief]],
    stack,
    market: dict,
    asset: dict | None = None,
    journals: dict[str, list[str]] | None = None,
) -> tuple[list[PersonaBelief], float]:
    """Every awake judging person with at least one fact rewrites their beliefs for the
    week. A belief not written from one of their facts is dropped by the service; an
    empty or failed reflection keeps last week's rows. Returns the rows and the cost."""
    after = {d.persona_code: d for d in day_records}
    sem = asyncio.Semaphore(AI_SETTINGS.PERSONA_CONCURRENCY_LIMIT)

    async def one(p: Persona) -> tuple[list[PersonaBelief], float]:
        code = p.persona_code
        facts = experience.get(code) or []
        if code not in judging or code in asleep or not facts:
            return [], 0.0
        if code in results and results[code].decision.is_fallback:
            return [], 0.0
        payload = {
            "me": _me(p, stack),
            "asset": asset,
            "my_experience": facts,
            "my_beliefs": [b.text for b in beliefs_now.get(code, [])] or None,
            "my_journal": (
                list((journals or {}).get(code, [])) + ([after[code].decision.journal] if code in after and after[code].decision.journal else [])
                if journals is not None else (list(after[code].state_after.journal) if code in after else [])
            ),
            "week": {"date": day.isoformat(), "close": market.get("close"),
                     "price_change_7d_pct": market.get("price_change_7d_pct")},
        }
        try:
            service = reflect_service_factory(p, stack)
            async with sem:
                reply = await service.execute(build_reflect_user_prompt(payload))
            usage = service.last_usage() if hasattr(service, "last_usage") else {}
            cost = usage_cost(getattr(service, "answered_model", "") or p.model_key, usage)
            return [PersonaBelief(persona_code=code, simulation_date=day, text=b.text, from_fact=b.from_fact,
                                  note=reply.note or None) for b in reply.beliefs], cost
        except Exception as exc:  # noqa: BLE001 - last week's beliefs stand
            logger.info({"message": "persona_reflect_skipped", "persona": code, "error": str(exc)[:160]})
            return [], 0.0

    # Everyone reflects on their own week, PERSONA_CONCURRENCY_LIMIT at a time; rows keep the roster order.
    done = await asyncio.gather(*(one(p) for p in personas))
    out = [b for beliefs, _ in done for b in beliefs]
    cost = sum(c for _, c in done)
    return out, round(cost, 6)


def month_service_factory(persona: Persona, stack) -> PersonaMonthService:
    """The ``month`` service for one person. Module-level so hermetic tests replace it."""
    config = AI_SETTINGS.persona_config(persona.model_key)
    if persona.reasoning_effort:
        config = config.model_copy(update={"reasoning_effort": persona.reasoning_effort})
    return PersonaMonthService(config, stack.system_prompt(persona, task="month"), model_key=persona.model_key)


def is_month_end(day: date) -> bool:
    return (day + timedelta(days=1)).month != day.month


async def month_round(
    population_id: str,
    day: date,
    personas: list[Persona],
    judging: set[str],
    days_by_code: dict[str, list[PersonaDayRecord]],
    weeks_by_code: dict[str, list[str]],
    stack,
    asset: dict | None = None,
) -> tuple[list[PersonMemory], float]:
    """On the last day of a month every judging person who lived some of it writes what they
    will remember of it, PERSONA_CONCURRENCY_LIMIT at a time. Words only. Returns the rows and the cost."""
    first = day.replace(day=1)
    sem = asyncio.Semaphore(AI_SETTINGS.PERSONA_CONCURRENCY_LIMIT)

    async def one(p: Persona) -> tuple[PersonMemory | None, float]:
        code = p.persona_code
        mine = [d for d in days_by_code.get(code, []) if first <= d.simulation_date <= day]
        if code not in judging or not mine:
            return None, 0.0
        payload = {
            "me": _me(p, stack),
            "asset": asset,
            "month": {"from": first.isoformat(), "to": day.isoformat()},
            "my_weeks": weeks_by_code.get(code) or None,
            "my_experience": experience_facts(mine, day + timedelta(days=1)) or None,
            "my_journal": [f"{d.simulation_date.isoformat()}: {d.decision.journal}" for d in mine if d.decision.journal],
        }
        try:
            service = month_service_factory(p, stack)
            async with sem:
                text = await service.execute(build_month_user_prompt(payload))
            usage = service.last_usage() if hasattr(service, "last_usage") else {}
            cost = usage_cost(getattr(service, "answered_model", "") or p.model_key, usage)
            return PersonMemory(persona_code=code, kind="month", period_start=first, period_end=day, text=text), cost
        except Exception as exc:  # noqa: BLE001 - a month not written is a gap, never a lost day
            logger.info({"message": "persona_month_skipped", "persona": code, "error": str(exc)[:160]})
            return None, 0.0

    done = await asyncio.gather(*(one(p) for p in personas))
    return [m for m, _ in done if m is not None], round(sum(c for _, c in done), 6)
