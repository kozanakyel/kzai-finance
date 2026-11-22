"""One wake-up for the whole crowd: who looks, how they feel, what they do and write. Words only.

At a wake moment (08:00 or 16:00 UTC) every person with a written life is placed in their own
day: their day plan, in their own time zone, says what they are doing. Jev reads that moment and
gives probabilities for whether they look, their mood and what they do first; a seeded draw picks.
Whoever looks gets one PydanticAI call in their own voice, with their tools: a note for their
notebook, and a post, a message or a follow change when they came to do that. Everyone at once.
Their words reach the next wake and the close; the note reaches their own close. No money moves.
"""
from __future__ import annotations

import asyncio
import json
from datetime import date, datetime, time, timedelta, timezone
from typing import Literal

from pydantic import BaseModel, Field

from app.config.ai_settings import AI_SETTINGS
from app.config.pricing import usage_cost
from app.crowd.chain import _live_searcher, ensure_population
from app.crowd.inputs import pages_for, tools_of
from app.crowd.population import load_judgement_stack
from app.crowd.ports import IDataStore
from app.infra.llm.jev import decide
from app.infra.services.tracing import trace_attributes, traceable
from app.market.assets import get_asset
from app.market.models import DailyPrice
from app.people.memory import memory_layers, recent_journal
from app.people.models import FollowChange, Persona, PersonaDayRecord, PersonaToolCall
from app.people.stack import build_wake_user_prompt
from app.people.tools import ToolRunner, ToolSnapshot, paper_sections, tool_schemas
from app.people.wake_service import PersonaWakeService
from app.shared.logger import get_logger
from app.society.attention import attention_from_traits
from app.society.memory import talk_of_the_town
from app.society.messages import build_feed, group_members, social_from_traits
from app.society.models import PersonaRelation, PersonaWake, Social
from app.society.network import (
    accept_changes,
    current_follows,
    follows_view,
    seen_around,
    visible_codes,
)
from app.society.seeds import seed_namespace
from app.society.wakes import (
    ACTIONS,
    LOOK,
    MOODS,
    WORD_ACTIONS,
    day_so_far,
    draw,
    local_slot,
    seed_key,
    since_close,
    slot_label,
    unexplained_move,
    wake_messages,
    wake_moment,
    wake_state,
)

logger = get_logger("app.crowd.wakes")

WAKE_INSTRUCTIONS = (
    "You judge one moment in the day of a real retail investor in a small crowd that trades one coin. "
    "Read where they are, what they are doing, what happened to their money and what is in their feed, "
    "and say how this person would most likely act right now."
)


class WakeQuestions(BaseModel):
    """What this person does at this moment of their day."""

    looks: Literal[LOOK] = Field(description="Do they pick up their phone and look at the market now?")
    mood: Literal[MOODS] = Field(description="How do they feel right now?")
    action: Literal[ACTIONS] = Field(description="If they look, what do they do first?")


def wake_service_factory(persona: Persona, stack, system_prompt: str, runner: ToolRunner | None,
                         schemas: list[dict]) -> PersonaWakeService:
    """The wake service for one person. Module-level so hermetic tests replace it."""
    config = AI_SETTINGS.persona_config(persona.model_key)
    return PersonaWakeService(config, system_prompt, tool_runner=runner, tool_schemas=schemas, model_key=persona.model_key)


async def jev_decide(state: str) -> tuple[dict, float]:
    """Jev's probabilities for one moment. Module-level so hermetic tests replace it."""
    _, probabilities, cost = await decide(WakeQuestions, WAKE_INSTRUCTIONS, state)
    return probabilities, cost


async def run_wake(
    symbol: str,
    day: date,
    at: time,
    store: IDataStore,
    population_id: str,
    hourly: list[tuple[datetime, float]],
    concurrency: int | None = None,
) -> list[PersonaWake]:
    """Wake the crowd once and store what happened. ``hourly`` is the day's (UTC time, price)."""
    with trace_attributes(session_id=f"{symbol} {day.isoformat()}", tags=["wake", symbol, slot_label(at)]):
        return await _run_wake(symbol, day, at, store, population_id, hourly, concurrency)


@traceable(run_type="chain", name="wake", process_inputs=lambda i: {"symbol": i.get("symbol"), "day": str(i.get("day")),
                                                                    "at": str(i.get("at")), "population": i.get("population_id")},
           process_outputs=lambda wakes: {"people": len(wakes), "looked": sum(1 for w in wakes if w.looked),
                                          "posts": sum(1 for w in wakes if w.post)})
async def _run_wake(
    symbol: str,
    day: date,
    at: time,
    store: IDataStore,
    population_id: str,
    hourly: list[tuple[datetime, float]],
    concurrency: int | None = None,
) -> list[PersonaWake]:
    label = slot_label(at)
    moment = wake_moment(day, at)
    personas = await ensure_population(store, population_id)
    stack = load_judgement_stack(population_id)
    if stack is None:
        return []
    people = [p for p in personas if stack.uses_judgement(p) and stack.life_written(p.persona_code)]
    by_code = {p.persona_code: p for p in personas}
    namespace = seed_namespace(population_id)

    previous = await store.fetch_latest_persona_states(population_id, symbol, day)
    prev_runs = await store.fetch_crowd_runs(population_id, symbol, day - timedelta(days=1), day - timedelta(days=1))
    close = prev_runs[-1].close if prev_runs else next((r.order.price for r in previous.values()), None)
    market = {"close_yesterday": close, **since_close(hourly, moment, close)}

    socials = {p.persona_code: social_from_traits(p.traits) for p in personas}
    relations = await _optional(store.fetch_persona_relations(population_id, symbol, day), [])
    follows_now = current_follows({c: (s.follows if s else []) for c, s in socials.items()}, relations)
    socials = {c: (s.model_copy(update={"follows": follows_now.get(c, [])}) if s
                   else Social(follows=follows_now[c]) if follows_now.get(c) else None) for c, s in socials.items()}
    friends_of = {c: list(s.friends) if s else [] for c, s in socials.items()}
    mates: dict[str, set[str]] = {}
    for members in group_members(socials).values():
        for c in members:
            mates.setdefault(c, set()).update(m for m in members if m != c)
    roles = {c: stack.homes[c].social_role for c in by_code if c in stack.homes}

    yesterday_messages = await _optional(store.fetch_persona_messages(population_id, symbol, day - timedelta(days=1),
                                                                      day - timedelta(days=1)), [])
    earlier = [w for w in await _optional(store.fetch_persona_wakes(population_id, symbol, day), []) if w.slot < label]
    today_words = wake_messages(earlier)
    my_days: dict[str, list[PersonaDayRecord]] = {}
    for d in await store.fetch_population_days(population_id, symbol):
        if d.simulation_date < day:
            my_days.setdefault(d.persona_code, []).append(d)
    memories = await _optional(store.fetch_person_memories(population_id, symbol, day - timedelta(days=1)), [])
    town = talk_of_the_town(await _optional(store.fetch_society_memories(population_id, symbol, day - timedelta(days=1)), []), day)
    papers = await store.fetch_newspapers(symbol, day - timedelta(days=1), day - timedelta(days=1))
    digest = (papers[-1].digest or None) if papers else None
    prices: list[DailyPrice] = await store.fetch_prices(symbol, day - timedelta(days=40), day - timedelta(days=1))
    live = day >= datetime.now(timezone.utc).date()
    searcher = _live_searcher() if live else None
    # A replayed wake re-reads the searches the live wake stored and never searches again.
    stored_searches: dict[str, dict[str, list]] = {}
    if not live:
        for call in await _optional(store.fetch_persona_tool_calls(population_id, symbol, day), []):
            if call.tool == "web_search" and call.ok:
                stored_searches.setdefault(call.persona_code, {})[
                    str(call.arguments.get("query", "")).strip().lower()] = json.loads(call.result)
    tool_calls: list[PersonaToolCall] = []
    asset = get_asset(symbol).prompt_block()
    sem = asyncio.Semaphore(concurrency or AI_SETTINGS.PERSONA_CONCURRENCY_LIMIT)

    async def one(p: Persona) -> PersonaWake:
        code = p.persona_code
        home = stack.homes[code]
        life = home.life
        local_time, slot = local_slot(life, moment)
        yesterday = previous.get(code)
        feed = build_feed(code, socials.get(code), today_words, yesterday_messages)
        around = seen_around(code, follows_now, friends_of, mates, roles, today_words + yesterday_messages)
        who = f"{life.age}, {life.job}, living in {life.place}."
        attention = attention_from_traits(p.traits)
        surprise = unexplained_move(market.get("move_since_close_pct"), attention.move_pct if attention else None)
        state = wake_state(who, local_time, slot, market, (
            {"action": yesterday.order.side.value, "journal": yesterday.decision.journal,
             "unrealized_pnl_pct": yesterday.state_after.unrealized_pnl_pct} if yesterday else None), feed,
            surprised=surprise is not None)
        row = PersonaWake(population_id=population_id, symbol=symbol, simulation_date=day, slot=label,
                          persona_code=code, local_time=local_time, doing=slot.what if slot else "")
        try:
            probabilities, jev_cost = await jev_decide(state)
        except Exception as exc:  # noqa: BLE001 - nobody wakes on a model that cannot answer
            logger.warning({"message": "wake_jev_failed", "persona": code, "error": str(exc)[:200]})
            return row
        looked = draw(probabilities.get("looks", {}), LOOK, seed_key(namespace, code, day, label, "looks")) == "looks"
        mood = draw(probabilities.get("mood", {}), MOODS, seed_key(namespace, code, day, label, "mood"))
        action = draw(probabilities.get("action", {}), ACTIONS, seed_key(namespace, code, day, label, "action"))
        row = row.model_copy(update={"looked": looked, "mood": mood, "action": action if looked else "",
                                     "probabilities": probabilities, "cost_usd": round(jev_cost, 6)})
        if not looked:
            return row
        weeks, months = memory_layers([m for m in memories if m.persona_code == code])
        payload = {
            "me": {"code": code, "friends": (socials.get(code).friends if socials.get(code) else {}),
                   "follows": follows_view(code, follows_now, my_days, market.get("price") or close or 0.0, day)},
            "asset": asset,
            "now": {"local_time": local_time, "doing": row.doing, "mood": mood, "action": action,
                    "unexplained_move": surprise},
            "market": market,
            "my_pages": pages_for(p, digest),
            "feed": feed,
            "seen_around": around,
            "talk_of_the_town": town,
            "my_day_so_far": day_so_far(earlier, code),
            "my_journal": recent_journal(my_days.get(code, []), day),
        }
        tools = tools_of(p)
        snapshot = ToolSnapshot(day=day, digest=digest, prices=prices, my_days=my_days.get(code, []), feed=feed,
                                tools=tools, live=live, searcher=searcher,
                                stored_searches=stored_searches.get(code, {}),
                                price_decimals=get_asset(symbol).price_decimals)
        runner = ToolRunner(snapshot, code)
        system = stack.system_prompt(p, task="wake", weeks=weeks or None, months=months or None)
        async with sem:
            try:
                schemas = tool_schemas(tools, has_feed=bool(feed), sections=paper_sections(digest))
                service = wake_service_factory(p, stack, system, runner, schemas)
                words = await service.execute(build_wake_user_prompt(payload))
            except Exception as exc:  # noqa: BLE001 - a silent wake is still a wake
                logger.warning({"message": "wake_words_failed", "persona": code, "error": str(exc)[:200]})
                return row
        # What they looked up at this wake, kept like the close's tool calls (a wake has no run).
        tool_calls.extend(c.model_copy(update={"population_id": population_id, "persona_code": code,
                                               "symbol": symbol, "simulation_date": day}) for c in runner.calls)
        usage = service.last_usage() if hasattr(service, "last_usage") else {}
        answered = getattr(service, "answered_model", "") or p.model_key
        cost = usage_cost(answered, usage)
        friends = set(friends_of.get(code, []))
        dms = [words.dm] if words.dm and str(words.dm.get("to")) in friends else []
        return row.model_copy(update={
            "note": words.note, "expected": getattr(words, "expected", None), "post": words.post, "dms": dms,
            "follow": words.follow.model_dump() if words.follow else None,
            "unfollow": words.unfollow.model_dump() if words.unfollow else None,
            "answered_by": answered if answered.startswith("deepseek:") else "",
            "tokens_in": int(usage.get("input_tokens") or 0), "tokens_out": int(usage.get("output_tokens") or 0),
            "cost_usd": round(row.cost_usd + cost, 6),
        })

    wakes = list(await asyncio.gather(*(one(p) for p in people)))

    # Follow changes made at the wake, under the same rules as at the close.
    new_relations: list[PersonaRelation] = []
    for w in wakes:
        if not (w.follow or w.unfollow):
            continue
        visible = visible_codes({"feed": build_feed(w.persona_code, socials.get(w.persona_code), today_words, yesterday_messages),
                                 "seen_around": seen_around(w.persona_code, follows_now, friends_of, mates, roles,
                                                            today_words + yesterday_messages),
                                 "me": {"friends": dict(socials.get(w.persona_code).friends) if socials.get(w.persona_code) else {}}})
        rows, _ = accept_changes(
            w.persona_code, FollowChange(**w.follow) if w.follow else None, FollowChange(**w.unfollow) if w.unfollow else None,
            follows_now.get(w.persona_code, []), visible, set(by_code), relations, day, roles.get(w.persona_code, ""),
        )
        new_relations.extend(r.model_copy(update={"population_id": population_id, "symbol": symbol}) for r in rows)

    await store.append_persona_wakes(wakes)
    if new_relations:
        await store.append_persona_relations(new_relations)
    if tool_calls:
        try:
            await store.append_persona_tool_calls(tool_calls)
        except Exception as exc:  # noqa: BLE001 - the wakes are stored; these rows are telemetry
            logger.warning({"message": "wake_tool_calls_not_stored", "error": str(exc)[:200]})
    looked = sum(1 for w in wakes if w.looked)
    logger.info("wake_done symbol=%s date=%s slot=%s people=%d looked=%d posts=%d follows=%d cost=$%.4f",
                symbol, day, label, len(wakes), looked, sum(1 for w in wakes if w.post), len(new_relations),
                sum(w.cost_usd for w in wakes))
    return wakes


async def _optional(coro, default):
    try:
        return await coro
    except Exception:  # noqa: BLE001 - a database without the table still wakes
        return default


__all__ = ["WORD_ACTIONS", "WakeQuestions", "jev_decide", "run_wake", "wake_service_factory"]
