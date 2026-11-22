"""One crowd day: one population, one symbol, one day.

Reads the ``MarketDay``, wakes everyone up (mark to market, deposits, reflexes), draws who
looks, asks the awake people in two rounds, applies every order through the ledger, computes
flows, the book, the matrix and the verdict, lets the people talk and reflect, adds the
analyst's note and appends the run. Only the persona calls and the analyst touch a language
model; the numbers never depend on either succeeding. Nothing here fetches market data: a
day with no stored close does not run.
"""
from __future__ import annotations

import asyncio
import json
from datetime import date, datetime, timedelta

from app.config.ai_settings import AI_SETTINGS
from app.crowd.analyst import narrate_day
from app.crowd.attention import is_bored, looks_today
from app.crowd.audit import audit_day
from app.crowd.config import ARCHETYPE_LIMITS, DEFAULT_POPULATION_ID
from app.crowd.inputs import (
    build_judgement_payload,
    build_persona_payload,
    social_for,
    tools_of,
)
from app.crowd.models import CrowdRunRecord
from app.crowd.paper import PaperDraw, draw_papers, paper_state
from app.crowd.population import load_judgement_stack, sync_population
from app.crowd.population_builder import build_population
from app.crowd.ports import IDataStore
from app.crowd.society_month import society_month
from app.crowd.wallets import belief_balance, forced_flows, initial_state
from app.finance.flows import (
    DEFAULT_IMPACT_COEFFICIENT,
    DEFAULT_VERDICT_MARGIN,
    aggregate_flows,
    cohort_flows,
    crowd_implied_move_pct,
    verdict_from_flow,
)
from app.finance.income import apply_deposit, deposit_for, income_from_traits
from app.finance.ledger import (
    MIN_ORDER_USD,
    apply_order,
    mark_to_market,
    order_capacity,
    personal_limits,
)
from app.finance.market_maker import update_market_maker
from app.finance.models import MarketMakerBook, OrderSide, WalletState
from app.finance.payoff import trap_side
from app.finance.reflexes import (
    apply_standing_orders,
    disarm_reflex,
    effective_reflexes,
    evaluate_reflexes,
    rearm_reflexes,
)
from app.infra.services.tracing import drop_store, get_current_run_tree, traceable
from app.market.calendar import run_mode
from app.market.load_day import load_market_day
from app.people.agent import PersonaAgent, PersonaCallResult
from app.people.experience import experience_facts
from app.people.homes import list_codes
from app.people.memory import memory_layers, recent_journal, week_memory
from app.people.outlook import last_outlook_block
from app.people.models import (
    Persona,
    PersonaBelief,
    PersonaDayRecord,
    PersonaDecision,
    PersonMemory,
)
from app.people.tools import (
    SearchBudget,
    ToolRunner,
    ToolSnapshot,
    make_searcher,
    paper_sections,
    tool_schemas,
)
from app.shared.logger import get_logger
from app.society.attention import attention_from_traits
from app.society.memory import day_event, talk_of_the_town
from app.society.messages import (
    build_feed,
    group_members,
    messages_from_decision,
    social_from_traits,
    top_posts,
)
from app.society.models import (
    PersonaMessage,
    PersonaRelation,
    PersonaWake,
    Social,
    SocietyMemory,
)
from app.society.network import (
    accept_changes,
    current_follows,
    follows_view,
    seen_around,
    visible_codes,
)
from app.society.patterns import close_move_pct, day_story
from app.society.rounds import evening_round, is_month_end, month_round, reflect_round
from app.society.seeds import seed_namespace
from app.society.wakes import day_so_far, wake_messages

logger = get_logger("app.crowd.chain")


def _live_searcher():
    """Live runs only: each person's ladder (their own provider, then Tavily, TinyFish and
    Keenable) over Tavily directly and Treg for the rest (``persona_tools.make_searcher``).
    None when neither key is configured: the tool says 'unavailable'."""
    try:
        from app.config.settings import settings

        tavily = treg = None
        if settings.tavily_api_key:
            from app.infra.services.tavily_service import TavilyService
            tavily = TavilyService()
        if settings.treg_api_key:
            from app.infra.services.treg_service import TregService
            treg = TregService()
        if tavily is None and treg is None:
            return None
        return make_searcher(treg=treg, tavily=tavily)
    except Exception:  # noqa: BLE001 - no search is a disclosed absence, never a crash
        return None


@traceable(run_type="chain", name="population", tags=["crowd"], process_inputs=drop_store,
           process_outputs=lambda ps: {"n_personas": len(ps)})
async def ensure_population(
    store: IDataStore, population_id: str, seed: int = 42
) -> list[Persona]:
    """The stored roster; minted on first use. A population with home folders
    is synced from them; one without (``crowd-v1``
    and test populations) is built from the RNG stream as before."""
    personas = await store.fetch_personas(population_id)
    if personas:
        return personas
    if list_codes(population_id):
        report = await sync_population(store, population_id, apply=True)
        personas = await store.fetch_personas(population_id)
        logger.info("population_synced id=%s %s", population_id, report.summary())
        return personas
    personas = build_population(population_id, seed=seed)
    await store.upsert_personas(personas)
    logger.info("population_minted id=%s n=%d", population_id, len(personas))
    return personas


def _crowd_day_summary(record):
    if record is None:
        return {"ran": False, "reason": "no stored close for the day"}
    return {
        "ran": True, "run_id": str(record.run_id), "mode": record.mode, "close": record.close,
        "verdict": record.verdict, "verdict_margin": record.verdict_margin, "trap_side": record.trap_side,
        "net_flow_usd": record.net_flow_usd, "gross_flow_usd": record.gross_flow_usd,
        "flow_ratio": record.flow_ratio, "activity_ratio": record.activity_ratio,
        "heads": {"buy": record.heads_buy, "sell": record.heads_sell, "hold": record.heads_hold, "asleep": record.heads_asleep},
        "headcount_herding": record.headcount_herding, "capital_herding": record.capital_herding,
        "market_maker": record.market_maker.model_dump(),
        "n_personas": record.n_personas, "n_fallback": record.n_fallback,
        "n_reflex_orders": record.n_reflex_orders, "deposits_usd": record.deposits_usd,
        "belief_balance": record.belief_balance, "pent_up_buy_usd": record.pent_up_buy_usd,
        "cost_usd": record.cost_usd, "warnings": record.warnings,
        "narrative_fallback": (record.payload.get("narrative") or {}).get("is_fallback"),
    }


@traceable(run_type="chain", name="crowd_day", tags=["crowd"], process_inputs=drop_store,
           process_outputs=_crowd_day_summary)
async def run_crowd_day(
    symbol: str,
    day: date,
    store: IDataStore,
    population_id: str = DEFAULT_POPULATION_ID,
    seed: int = 42,
    verdict_margin: float = DEFAULT_VERDICT_MARGIN,
    impact_coefficient: float = DEFAULT_IMPACT_COEFFICIENT,
    concurrency: int | None = None,
    narrate: bool = True,
) -> CrowdRunRecord | None:
    """Run one day and append it. Returns the record, or None when the day has no close.

    ``narrate`` adds the analyst's note (one gpt-5-mini call) to the row's payload
    before it is written; the numbers never depend on it.
    """
    mode = run_mode(day)
    warnings: list[str] = []
    span = get_current_run_tree()
    if span is not None:
        span.add_metadata({"symbol": symbol, "date": day.isoformat(), "population": population_id, "mode": mode})
        span.add_tags([mode])

    personas = await ensure_population(store, population_id, seed=seed)
    personas_by_code = {p.persona_code: p for p in personas}
    stack = load_judgement_stack(population_id)
    judging = {p.persona_code for p in personas if stack is not None and stack.uses_judgement(p)}

    market_day = await load_market_day(store, symbol, day)
    if market_day is None:
        logger.warning("crowd_day_no_close symbol=%s date=%s", symbol, day)
        return None
    warnings.extend(market_day.warnings)
    market, close, prices = market_day.market, market_day.close, market_day.prices
    sentiment, digest = market_day.sentiment, market_day.digest

    previous = await store.fetch_latest_persona_states(population_id, symbol, day)
    prev_runs = await store.fetch_crowd_runs(population_id, symbol, day - timedelta(days=400), day - timedelta(days=1))
    book = prev_runs[-1].market_maker if prev_runs else MarketMakerBook()
    yesterday = {
        code: rec for code, rec in previous.items()
        if rec.simulation_date == day - timedelta(days=1)
    }
    if previous and not yesterday:
        warnings.append("Gap before this day — social signals reflect the last stored day, not yesterday")
        yesterday = previous

    # Wake everyone up: value yesterday's wallet at today's close, add the cash that
    # arrives today on a schedule, then run the reflexes.
    states_before: dict[str, WalletState] = {}
    deposits: dict[str, float] = {}
    fills: dict[str, PersonaCallResult] = {}
    for p in personas:
        prev = previous.get(p.persona_code)
        state = initial_state(p, close) if prev is None else mark_to_market(prev.state_after, close, day)
        usd = deposit_for(income_from_traits(p.traits), day)
        if usd > 0:
            state = apply_deposit(state, usd, close)
        deposits[p.persona_code] = usd
        reflexes = effective_reflexes(p.traits, state)
        state = rearm_reflexes(state, reflexes)
        fill = evaluate_reflexes(reflexes, state, close, day)
        if fill is not None:
            # The one-order rule: a standing order or a schedule is the day's order and
            # the person is not asked. No call, no tokens, an automatic journal line.
            # An exit that fires is disarmed until P&L crosses back over its level.
            state = disarm_reflex(state, fill.name, close)
            fills[p.persona_code] = PersonaCallResult(PersonaDecision(**fill.decision.model_dump()), "", 0.0, 0, 0, 0.0)
        states_before[p.persona_code] = state

    # Who looks today. A seeded draw per person and day; a losing
    # position, a big move or boredom raise the odds. Asleep = HOLD, no call, no input.
    abs_move = abs(market.get("price_change_24h_pct") or 0.0)
    asleep: dict[str, PersonaCallResult] = {}
    bored: dict[str, bool] = {}
    for p in personas:
        code = p.persona_code
        if code not in judging or code in fills:
            continue
        state = states_before[code]
        bored[code] = is_bored(state, p.traits)
        if not looks_today(population_id, code, day, attention_from_traits(p.traits), state, abs_move, p.traits):
            asleep[code] = PersonaCallResult(
                PersonaDecision(trigger="none", action=OrderSide.HOLD, order_source="asleep", asleep=True,
                                prompt_version="019", journal=""),
                "", 0.0, 0, 0, 0.0,
            )
    socials = {p.persona_code: social_from_traits(p.traits) for p in personas}
    # Who reads whom today: the seed lists in persona.yaml with every earlier change applied.
    relations: list[PersonaRelation] = []
    try:
        relations = await store.fetch_persona_relations(population_id, symbol, day - timedelta(days=1))
    except Exception as exc:  # noqa: BLE001 - a database without the table runs on the seed lists
        warnings.append(f"Relations could not be read: {exc!r}")
    follows_now = current_follows({c: (s.follows if s else []) for c, s in socials.items()}, relations, before=day)
    socials = {
        c: (s.model_copy(update={"follows": follows_now.get(c, [])}) if s
            else Social(follows=follows_now[c]) if follows_now.get(c) else None)
        for c, s in socials.items()
    }
    roles = {c: stack.homes[c].social_role for c in judging if stack is not None and c in stack.homes}
    friends_of = {c: list(s.friends) if s else [] for c, s in socials.items()}
    mates: dict[str, set[str]] = {}
    for members in group_members(socials).values():
        for c in members:
            mates.setdefault(c, set()).update(m for m in members if m != c)
    rounds = {p.persona_code: str(p.traits.get("round") or "B") for p in personas if p.persona_code in judging}
    yesterday_messages: list[PersonaMessage] = []
    if judging:
        try:
            yesterday_messages = await store.fetch_persona_messages(
                population_id, symbol, day - timedelta(days=1), day - timedelta(days=1)
            )
        except Exception as exc:  # noqa: BLE001 - a database without the table still runs
            warnings.append(f"Yesterday's messages could not be read: {exc!r}")

    # Today's wake-ups (and yesterday's, for posts written after yesterday's close): their words
    # reach the feeds, and each person's own wake notes reach their close.
    wakes_today: list[PersonaWake] = []
    if judging:
        try:
            wakes_today = await store.fetch_persona_wakes(population_id, symbol, day)
            yesterday_messages = yesterday_messages + wake_messages(
                await store.fetch_persona_wakes(population_id, symbol, day - timedelta(days=1)))
        except Exception as exc:  # noqa: BLE001 - a database without the table still runs
            warnings.append(f"Wake-ups could not be read: {exc!r}")
    wake_words = wake_messages(wakes_today)

    # Did they open today's paper? Everyone who looks today and has a written life: one Jev
    # draw each, all at once, seeded per person and day. Whoever did not open it gets no pages
    # (front page included); read_section stays offered. Everyone else reads as before.
    paper: dict[str, PaperDraw] = {}
    if digest is not None and stack is not None:
        states = {}
        for p in personas:
            code = p.persona_code
            if (code not in judging or code in fills or code in asleep or not stack.life_written(code)
                    or stack.homes[code].life is None):
                continue
            last = previous.get(code)
            states[code] = paper_state(
                stack.homes[code].life, day, market, states_before[code],
                {"action": last.order.side.value, "journal": last.decision.journal} if last else None,
                day_so_far(wakes_today, code),
            )
        paper = await draw_papers(seed_namespace(population_id), day, states)

    # My own history as facts, and what I wrote on my last reflection.
    # Read before any model turn; a database without the beliefs table still runs.
    my_days: dict[str, list[PersonaDayRecord]] = {}
    experience: dict[str, list[str]] = {}
    beliefs_now: dict[str, list[PersonaBelief]] = {}
    if judging:
        for d in await store.fetch_population_days(population_id, symbol):
            if d.simulation_date < day:
                my_days.setdefault(d.persona_code, []).append(d)
        for code, mine in my_days.items():
            mine.sort(key=lambda d: d.simulation_date)
            experience[code] = experience_facts(mine, day)
        try:
            beliefs_now = await store.fetch_latest_persona_beliefs(population_id, symbol)
        except Exception as exc:  # noqa: BLE001
            warnings.append(f"Beliefs could not be read: {exc!r}")
    # The last 14 days of my journal, dated; older days stay stored and open through the notebook
    # tool. My weeks (last eight) and months (all) as I wrote them (owner's window, 2026-11-08).
    journals = {code: recent_journal(mine, day) for code, mine in my_days.items()}
    memories: list[PersonMemory] = []
    if judging:
        try:
            memories = await store.fetch_person_memories(population_id, symbol, day - timedelta(days=1))
        except Exception as exc:  # noqa: BLE001 - a database without the table still runs
            warnings.append(f"Memories could not be read: {exc!r}")
    layers = {code: memory_layers([m for m in memories if m.persona_code == code]) for code in judging}
    society: list[SocietyMemory] = []
    if judging:
        try:
            society = await store.fetch_society_memories(population_id, symbol, day - timedelta(days=1))
        except Exception as exc:  # noqa: BLE001 - a database without the table still runs
            warnings.append(f"Society memories could not be read: {exc!r}")
    town = talk_of_the_town(society, day)

    def judgement_payload(p: Persona, feed: list[dict] | None, posts: list[PersonaMessage]) -> dict:
        code = p.persona_code
        opened = paper[code].opened if code in paper else True
        return build_judgement_payload(
            p, states_before[code], market, sentiment, digest if opened else None, feed=feed,
            experience=experience.get(code) or None, bored=bored.get(code, False),
            asset=market_day.asset.prompt_block(),
            life_written=bool(stack and stack.life_written(code)),
            follows=follows_view(code, follows_now, my_days, close, day),
            seen_around=seen_around(code, follows_now, friends_of, mates, roles, posts),
            journal=journals.get(code, []),
            talk_of_the_town=town,
            day_so_far=day_so_far(wakes_today, code),
            last_outlook=last_outlook_block(my_days.get(code, []), close),
        )

    payloads = {
        p.persona_code: (
            judgement_payload(p, build_feed(p.persona_code, socials[p.persona_code], wake_words, yesterday_messages),
                              wake_words + yesterday_messages)
            if p.persona_code in judging
            else build_persona_payload(
                p, states_before[p.persona_code], market, sentiment, digest,
                social_for(p, yesterday, personas_by_code, market_day.asset.unit_name),
            )
        )
        for p in personas
    }

    # The read-only tool snapshot, loaded before any model turn. A
    # replay re-reads the live day's stored searches and never searches.
    runners: dict[str, ToolRunner] = {}
    schemas: dict[str, list[dict]] = {}
    if judging:
        stored_searches: dict[str, dict[str, list]] = {}
        if mode != "live":
            try:
                for call in await store.fetch_persona_tool_calls(population_id, symbol, day):
                    if call.tool == "web_search" and call.ok:
                        stored_searches.setdefault(call.persona_code, {})[str(call.arguments.get("query", "")).strip().lower()] = json.loads(call.result)
            except Exception as exc:  # noqa: BLE001 - a replay without the table still runs
                warnings.append(f"Stored tool calls could not be read for the replay: {exc!r}")
        searcher = _live_searcher() if mode == "live" else None
        budget = SearchBudget()
        for p in personas:
            if p.persona_code not in judging or p.persona_code in fills or p.persona_code in asleep:
                continue
            tools = tools_of(p)
            snapshot = ToolSnapshot(
                day=day, digest=digest, prices=prices, my_days=my_days.get(p.persona_code, []),
                feed=payloads[p.persona_code].get("feed"),
                tools=tools, live=mode == "live", searcher=searcher,
                stored_searches=stored_searches.get(p.persona_code, {}), search_budget=budget,
                price_decimals=market_day.asset.price_decimals,
            )
            runners[p.persona_code] = ToolRunner(snapshot, p.persona_code)
            schemas[p.persona_code] = tool_schemas(tools, has_feed=True, sections=paper_sections(digest))

    # ── the only paid step: the persona calls in two rounds, no DB session open ──
    # Round A (the early movers) decides first; its posts and DMs reach Round B the
    # same day. Everyone else, checklist people included, is Round B.
    sem = asyncio.Semaphore(concurrency or AI_SETTINGS.PERSONA_CONCURRENCY_LIMIT)
    asked = [p for p in personas if p.persona_code not in fills and p.persona_code not in asleep]
    round_a = [p for p in asked if p.persona_code in judging and rounds.get(p.persona_code) == "A"]
    round_b = [p for p in asked if p not in round_a]
    messages: list[PersonaMessage] = []

    def make_agent(p: Persona) -> PersonaAgent:
        if p.persona_code in judging:
            mine = [b.text for b in beliefs_now.get(p.persona_code, [])] or None
            weeks, months = layers.get(p.persona_code, ([], []))
            return PersonaAgent(p, system_prompt=stack.system_prompt(p, beliefs=mine, weeks=weeks or None, months=months or None),
                                judgement=True,
                                tool_runner=runners.get(p.persona_code), tool_schemas=schemas.get(p.persona_code))
        return PersonaAgent(p)

    async def run_round(people: list[Persona], round_name: str) -> dict[str, PersonaCallResult]:
        agents = {p.persona_code: make_agent(p) for p in people}

        async def one(code: str):
            async with sem:
                return code, await agents[code].run(payloads[code])

        out = dict(await asyncio.gather(*(one(p.persona_code) for p in people)))
        for agent in agents.values():
            await agent.aclose()
        for p in people:
            if p.persona_code in judging:
                friends = (socials[p.persona_code].friends if socials[p.persona_code] else {}).keys()
                messages.extend(messages_from_decision(p.persona_code, out[p.persona_code].decision, round_name, day, friends))
        return out

    started = datetime.utcnow()
    results = await run_round(round_a, "A")
    round_a_messages = list(messages)
    for p in round_b:
        if p.persona_code in judging:
            feed = build_feed(p.persona_code, socials[p.persona_code], wake_words + round_a_messages, yesterday_messages)
            payloads[p.persona_code] = judgement_payload(p, feed, wake_words + round_a_messages + yesterday_messages)
            if p.persona_code in runners:
                runners[p.persona_code].snap.feed = feed
    results.update(await run_round(round_b, "B"))
    results.update(fills)
    results.update(asleep)
    talk_cost = await evening_round(
        population_id, day, personas, judging, results, asleep, socials, stack, messages, market, warnings,
        asset=market_day.asset.prompt_block(),
    )

    # Who changes whom they read from tomorrow: the person proposes, the code decides.
    new_relations: list[PersonaRelation] = []
    refused: list[dict] = []
    for code in sorted(judging):
        decision = results[code].decision if code in results else None
        if decision is None or decision.is_fallback or not (decision.follow or decision.unfollow):
            continue
        rows, notes = accept_changes(
            code, decision.follow, decision.unfollow, follows_now.get(code, []), visible_codes(payloads[code]),
            set(personas_by_code), relations, day, roles.get(code, ""),
        )
        new_relations.extend(rows)
        refused.extend({"code": code, "note": n} for n in notes)

    # ── ledger ──────────────────────────────────────────────────────────────
    run_id_record = CrowdRunRecord(
        population_id=population_id, symbol=symbol, simulation_date=day,
        generated_at=started, mode=mode, close=close,
    )
    day_records: list[PersonaDayRecord] = []
    orders = []
    states_after = []
    for p in personas:
        call = results[p.persona_code]
        drawn = paper.get(p.persona_code)
        if drawn is not None:
            # Whether they opened today's paper, and Jev's probability of yes, kept for the audit.
            call = PersonaCallResult(
                call.decision.model_copy(update={"paper_opened": drawn.opened, "paper_opened_p": drawn.p_opened}),
                call.input_hash, call.latency_s, call.tokens_in, call.tokens_out,
                call.cost_usd + drawn.cost_usd, call.n_turns,
            )
            results[p.persona_code] = call
        spec = personal_limits(ARCHETYPE_LIMITS[p.archetype], p.traits)
        after, order = apply_order(states_before[p.persona_code], call.decision, close, spec, day)
        # A stop or target the person asked for runs from tomorrow.
        after = apply_standing_orders(after, call.decision.standing_orders)
        orders.append(order)
        states_after.append(after)
        day_records.append(
            PersonaDayRecord(
                run_id=run_id_record.run_id, population_id=population_id,
                persona_code=p.persona_code, symbol=symbol, simulation_date=day,
                archetype=p.archetype, model=p.model_key,
                state_before=states_before[p.persona_code], input_hash=call.input_hash,
                decision=call.decision, order=order, state_after=after,
                latency_s=call.latency_s, tokens_in=call.tokens_in,
                tokens_out=call.tokens_out,
                cost_usd=round(call.cost_usd + sum(c.cost_usd for c in (runners[p.persona_code].calls if p.persona_code in runners else [])), 6),
                deposit_usd=deposits[p.persona_code],
                n_tool_calls=len(runners[p.persona_code].calls) if p.persona_code in runners else 0,
                round=(rounds.get(p.persona_code) if p.persona_code in judging and p.persona_code not in fills
                       and p.persona_code not in asleep else None),
            )
        )

    flows = aggregate_flows(orders, states_after)
    book = update_market_maker(book, orders, close)
    matrix = forced_flows(personas, states_after, ARCHETYPE_LIMITS, close)
    reflex_fills = [
        {"code": d.persona_code, "name": d.decision.trigger, "source": d.decision.order_source,
         "side": d.order.side.value, "usd": d.order.usd}
        for d in day_records
        if d.decision.order_source in ("reflex", "schedule") and d.order.side != OrderSide.HOLD
    ]
    # Sunday reflection. Words about my own week, written from the facts
    # of my ledger; stored as beliefs after the run and read into the stack from Monday.
    new_beliefs: list[PersonaBelief] = []
    reflect_cost = 0.0
    if judging and day.weekday() == 6:
        new_beliefs, reflect_cost = await reflect_round(
            population_id, day, personas, judging, results, asleep, day_records, experience, beliefs_now, stack, market,
            asset=market_day.asset.prompt_block(), journals=journals,
        )
    # The Sunday reflection is also that week's memory, in the person's own words.
    new_memories: list[PersonMemory] = []
    by_person: dict[str, list[PersonaBelief]] = {}
    for b in new_beliefs:
        by_person.setdefault(b.persona_code, []).append(b)
    for code, rows in by_person.items():
        week = week_memory(code, day, [b.text for b in rows], rows[0].note)
        if week is not None:
            new_memories.append(week)
    # The last day of a month: everyone who lived some of it writes what they will remember.
    month_cost = 0.0
    if judging and is_month_end(day):
        weeks_by_code = {
            code: [w for w in memory_layers([m for m in memories if m.persona_code == code]
                                            + [m for m in new_memories if m.persona_code == code])[0]]
            for code in judging
        }
        today_days = {d.persona_code: d for d in day_records}
        days_by_code = {code: list(my_days.get(code, [])) + ([today_days[code]] if code in today_days else [])
                        for code in judging}
        months, month_cost = await month_round(
            population_id, day, personas, judging, days_by_code, weeks_by_code, stack,
            asset=market_day.asset.prompt_block(),
        )
        new_memories.extend(months)

    beliefs = belief_balance([
        (d.decision.read, d.state_after,
         *order_capacity(states_before[d.persona_code], personal_limits(ARCHETYPE_LIMITS[d.archetype], personas_by_code[d.persona_code].traits), close))
        for d in day_records
    ])
    n_fallback = sum(1 for r in results.values() if r.decision.is_fallback)
    n_ungrounded = sum(1 for r in results.values() if r.decision.fallback_reason.startswith("ungrounded"))
    if n_fallback - n_ungrounded:
        warnings.append(f"{n_fallback - n_ungrounded} persona call(s) failed and were recorded as HOLD (is_fallback)")
    if n_ungrounded:
        warnings.append(f"{n_ungrounded} judgement answer(s) cited evidence that is not in the input and were recorded as HOLD")
    by_backup = [code for code, r in results.items() if r.decision.answered_by]
    if by_backup:
        warnings.append(f"{len(by_backup)} person(s) answered through the DeepSeek backup, not Claude: {', '.join(sorted(by_backup))}")
    # A decision to trade that the ledger could not fill (below the minimum order, or
    # nothing to spend/sell) is stored as a HOLD order; say so, or the head count hides it.
    n_unfilled = sum(
        1 for d in day_records
        if not d.decision.is_fallback
        and d.decision.action != OrderSide.HOLD
        and d.order.side == OrderSide.HOLD
    )
    if n_unfilled:
        warnings.append(
            f"{n_unfilled} BUY/SELL decision(s) could not be filled (under the "
            f"${MIN_ORDER_USD:g} minimum or nothing to trade) and were recorded as HOLD"
        )

    record = run_id_record.model_copy(
        update={
            "n_personas": len(personas),
            "n_called": len(asked) - n_fallback,
            "n_fallback": n_fallback,
            "heads_asleep": len(asleep),
            "n_reflex_orders": len(reflex_fills),
            "deposits_usd": round(sum(deposits.values()), 2),
            **flows,
            "crowd_implied_move_pct": crowd_implied_move_pct(flows["flow_ratio"], impact_coefficient),
            "verdict": verdict_from_flow(flows["flow_ratio"], verdict_margin),
            "verdict_margin": verdict_margin,
            "belief_balance": beliefs["belief_balance"],
            "pent_up_buy_usd": beliefs["pent_up_buy_usd"],
            "pent_up_sell_usd": beliefs["pent_up_sell_usd"],
            "market_maker": book,
            "forced_flows": matrix,
            "trap_side": trap_side(matrix, flows["crowd_equity_usd"]),
            "cost_usd": round(sum(d.cost_usd for d in day_records) + talk_cost + reflect_cost + month_cost, 6),
            "warnings": warnings,
            "payload": {
                "market": market,
                "sentiment": sentiment,
                "newspaper_sections_present": sorted(k for k, v in (digest or {}).items() if v),
                "cohort_flows": cohort_flows([(d.archetype, d.order) for d in day_records]),
                # The same table by sub-type (folder-minted people only).
                "subtype_cohort_flows": [
                    {**row, "subtype": row.pop("archetype")} for row in cohort_flows([
                        (personas_by_code[d.persona_code].subtype, d.order) for d in day_records
                        if personas_by_code[d.persona_code].subtype
                    ])
                ],
                "reflex_fills": reflex_fills,
                "belief": beliefs,
                "n_judgement": len(judging),
                "n_tool_calls": sum(len(r.calls) for r in runners.values()),
                "n_messages": len(messages),
                "top_posts": top_posts(messages),
                "n_beliefs": len(new_beliefs),
                "relations": [{"code": r.persona_code, "kind": r.kind, "other": r.other_code, "reason": r.reason}
                              for r in new_relations],
                "relations_refused": refused,
                "n_searches": sum(1 for r in runners.values() for c in r.calls if c.tool == "web_search" and c.ok),
                "impact_coefficient": impact_coefficient,
                "fee_bps": 10.0,
                "seed": seed,
            },
        }
    )

    # The day's patterns, from the ledger: who chased the candle, who sold yesterday's buy
    # lower today, who copied whom. Words for the note and the site; no money moves.
    last = prev_runs[-1] if prev_runs else None
    move = (
        close_move_pct(close, last.close) if last and last.simulation_date == day - timedelta(days=1)
        else market.get("price_change_24h_pct")
    )
    story = day_story(day_records, move, yesterday.values(), follows_now)
    record = record.model_copy(update={"payload": {**record.payload, "day_story": story.model_dump(mode="json")}})

    if narrate:
        narrative, narrative_cost = await narrate_day(
            record, day_records, digest, prev_runs[-1] if prev_runs else None
        )
        extra_warning = (
            [f"Analyst note unavailable: {narrative.fallback_reason}"] if narrative.is_fallback else []
        )
        record = record.model_copy(
            update={
                "payload": {**record.payload, "narrative": narrative.model_dump(mode="json")},
                "cost_usd": round(record.cost_usd + narrative_cost, 6),
                "warnings": record.warnings + extra_warning,
            }
        )

    # What the society will remember of today, and of the month on its last day.
    new_society: list[SocietyMemory] = []
    event = day_event(story, (record.payload.get("narrative") or {}).get("crowd_memory"))
    if event is not None:
        new_society.append(event)
    if judging and is_month_end(day):
        first = day.replace(day=1)
        events = [m for m in society if m.kind == "event" and m.period_end >= first] + [e for e in new_society]
        text, cost = await society_month(events, first, day)
        if text:
            new_society.append(SocietyMemory(kind="month", period_start=first, period_end=day, text=text))
            record = record.model_copy(update={"cost_usd": round(record.cost_usd + cost, 6)})
    if new_society:
        record = record.model_copy(update={"payload": {**record.payload, "society_memory": [
            {"kind": m.kind, "text": m.text} for m in new_society]}})

    try:
        await store.append_crowd_run(record, day_records)
    except Exception as exc:  # noqa: BLE001 - the calls are already paid for
        logger.warning("crowd_persist_failed symbol=%s date=%s: %r", symbol, day, exc)
        return record.model_copy(update={"warnings": warnings + [f"NOT STORED: {exc!r}"]})

    # Everything below is derived from the stored run and independent of each other, so it is
    # written at the same time. A failure is a warning: the day's numbers are already stored.
    stamp = {"run_id": record.run_id, "population_id": population_id, "symbol": symbol}
    tool_calls = [
        c.model_copy(update={**stamp, "persona_code": code, "simulation_date": day})
        for code, runner in runners.items() for c in runner.calls
    ]

    async def write(name: str, rows: list, append) -> None:
        if not rows:
            return
        try:
            await append(rows)
        except Exception as exc:  # noqa: BLE001 - the run is stored; these rows are words and telemetry
            logger.warning("crowd_%s_persist_failed symbol=%s date=%s: %r", name, symbol, day, exc)

    async def write_audit() -> None:
        try:
            audit = audit_day(record, personas, day_records, payloads)
            await store.upsert_crowd_run_audit(audit)
            logger.info(
                "crowd_audit_done date=%s rule=%s match=%s/%s can_buy=%d can_sell=%d",
                day, audit.rule_version, audit.n_match, audit.n_evaluated, audit.n_can_buy, audit.n_can_sell,
            )
        except Exception as exc:  # noqa: BLE001 - the run is stored; the audit can be backfilled
            logger.warning("crowd_audit_failed symbol=%s date=%s: %r", symbol, day, exc)

    await asyncio.gather(
        write("tool_calls", tool_calls, lambda rows: store.append_persona_tool_calls(rows)),
        write("messages", [m.model_copy(update=stamp) for m in messages], lambda rows: store.append_persona_messages(rows)),
        write("relations", [r.model_copy(update=stamp) for r in new_relations], lambda rows: store.append_persona_relations(rows)),
        write("beliefs", [b.model_copy(update=stamp) for b in new_beliefs], lambda rows: store.append_persona_beliefs(rows)),
        write("memories", [m.model_copy(update=stamp) for m in new_memories], lambda rows: store.append_person_memories(rows)),
        write("society", [m.model_copy(update=stamp) for m in new_society], lambda rows: store.append_society_memories(rows)),
        write_audit(),
    )

    logger.info(
        "crowd_day_done symbol=%s date=%s mode=%s verdict=%s net=%.0f gross=%.0f heads=%d/%d/%d asleep=%d "
        "reflex=%d deposits=%.0f belief=%s messages=%d fallback=%d cost=$%.4f",
        symbol, day, mode, record.verdict, record.net_flow_usd, record.gross_flow_usd,
        record.heads_buy, record.heads_sell, record.heads_hold, record.heads_asleep, record.n_reflex_orders,
        record.deposits_usd, record.belief_balance, len(messages), n_fallback, record.cost_usd,
    )
    return record
