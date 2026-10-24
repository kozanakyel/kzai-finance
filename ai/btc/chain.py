"""The ledgered crowd chain (plan 015): one population, one symbol, one day.

    load population (or mint it) -> load prices / sentiment / paper / yesterday's
    wallets -> mark to market -> build 7-block inputs -> N persona calls in parallel
    -> apply orders (ledger) -> aggregate flows, market-maker book, payoff matrix,
    verdict -> append crowd_run + persona_days.

Only the persona calls touch a model. No DB session is open across them.

Modes: ``live`` when ``day`` is the day whose bar just closed (00:00 UTC; the daily
cron runs after it and created that day's paper — ``core/btc/calendar.py``);
``replay`` for any older day — the paper stored for that day is read back, no search
runs. The chain never creates a paper.
"""
from __future__ import annotations

import asyncio
import json
import random
from datetime import date, datetime, timedelta

from ai.btc.agent import PersonaAgent, PersonaCallResult
from ai.btc.analyst_prompt import build_crowd_analyst_prompt
from ai.btc.analyst_service import CrowdAnalystService
from ai.btc.config import (
    ARCHETYPE_SPECS,
    JUDGEMENT_ARCHETYPES,
    RETAIL_ARCHETYPES,
    TRIGGER_TRAIT_KEYS,
    estimate_cost_usd,
)
from ai.btc.narrative import CrowdNarrative
from ai.btc.news.daily_newspaper_chain import digest_or_none
from ai.btc.personality import FinancialPersonalityType
from ai.btc.population import (
    load_archetype_base,
    load_population_homes,
    load_subtype,
    sync_population,
)
from ai.btc.population_builder import build_population
from ai.btc.tools import SearchBudget, ToolRunner, ToolSnapshot, make_searcher, tool_schemas
from ai.config.ai_settings import AI_SETTINGS
from ai.evaluation.checklist_audit import CURRENT_RULE_VERSION, audit_decision, audit_run
from ai.society.population import (
    list_codes,
    load_common,
    load_task,
)
from ai.society.reflect_service import PersonaReflectService
from ai.society.stack import assemble_system_prompt, build_reflect_user_prompt, build_talk_user_prompt
from ai.society.talk_service import PersonaTalkService
from core.analytics import build_market_stats, latest_rsi
from core.btc import (
    DEFAULT_IMPACT_COEFFICIENT,
    DEFAULT_VERDICT_MARGIN,
    MIN_ORDER_USD,
    aggregate_flows,
    apply_deposit,
    apply_order,
    apply_standing_orders,
    belief_balance,
    cohort_flows,
    crowd_implied_move_pct,
    deposit_for,
    disarm_reflex,
    effective_reflexes,
    evaluate_reflexes,
    experience_facts,
    forced_flows,
    income_from_traits,
    initial_state,
    is_bored,
    looks_today,
    mark_to_market,
    order_capacity,
    personal_spec,
    rearm_reflexes,
    run_mode,
    standing_orders_block,
    trap_side,
    update_market_maker,
    verdict_from_flow,
)
from core.btc.models import (
    CrowdRunAudit,
    CrowdRunRecord,
    MarketMakerBook,
    OrderSide,
    Persona,
    PersonaDayRecord,
    PersonaDecision,
    PersonaState,
    ReadDepth,
)
from core.btc.spec import Tools
from core.domain.entities import DailyPrice, DailySentiment
from core.domain.repositories import IDataStore
from core.society import (
    attention_from_traits,
    build_feed,
    group_members,
    messages_from_decision,
    social_from_traits,
    top_posts,
)
from core.society.models import (
    PersonaBelief,
    PersonaMessage,
)
from infra.libs.logger import get_logger
from infra.libs.tracing import drop_store, get_current_run_tree, provider_of, traceable

logger = get_logger("ai.btc.chain")

LOOKBACK_DAYS = 40          # enough closes for RSI(14) and the vol regime
# Key order of the market and sentiment blocks as the personas receive them. JSONB
# reorders object keys, so a rebuild from crowd_runs.payload restores this order.
MARKET_KEYS: tuple[str, ...] = (
    "date", "close", "price_change_24h_pct", "price_change_7d_pct", "rsi", "volatility", "vol_regime",
)
SENTIMENT_KEYS: tuple[str, ...] = ("overall", "trader", "bitcoin", "fed", "politics")
HEADLINE_CHARS = 160
WHALE = FinancialPersonalityType.WHALE_ACCUMULATOR.value


# ── input building (pure) ────────────────────────────────────────────────────

def headline_of(text: str | None, limit: int = HEADLINE_CHARS) -> str | None:
    if not text:
        return None
    first = text.strip().split(". ")[0].strip()
    if len(first) > limit:
        first = first[:limit].rsplit(" ", 1)[0] + "…"
    return first


def pages_for(persona: Persona, digest: dict[str, str | None] | None) -> dict | None:
    """This person's slice of the paper at their reading depth. None = no paper."""
    if digest is None:
        return None
    out: dict[str, str] = {}
    for section, depth in persona.reads.items():
        text = digest.get(section)
        if not text:
            continue
        out[section] = text if depth == ReadDepth.FULL.value else (headline_of(text) or "")
    return out or None


def social_for(
    persona: Persona,
    yesterday: dict[str, PersonaDayRecord],
    personas_by_code: dict[str, Persona],
) -> dict | None:
    """Whale alert (public on-chain, one-day lag) and retail chatter (counts only)."""
    if not yesterday:
        return None
    social: dict[str, str | None] = {}
    if persona.sees_whale_alert:
        whales = [
            d for d in yesterday.values()
            if personas_by_code.get(d.persona_code, None) is not None
            and personas_by_code[d.persona_code].archetype == WHALE
        ]
        lines = []
        for d in whales:
            if d.order.side == OrderSide.HOLD:
                lines.append(f"{d.persona_code} did not move yesterday.")
            else:
                verb = "bought" if d.order.side == OrderSide.BUY else "sold"
                lines.append(f"Whale alert: a large wallet {verb} about ${abs(d.order.usd):,.0f} of BTC yesterday.")
        social["whale_alert"] = " ".join(lines) or None
    if persona.sees_retail_chatter:
        parts = []
        for arch in RETAIL_ARCHETYPES:
            rows = [
                d for d in yesterday.values()
                if personas_by_code.get(d.persona_code) is not None
                and personas_by_code[d.persona_code].archetype == arch
                and d.persona_code != persona.persona_code
            ]
            if not rows:
                continue
            n = len(rows)
            b = sum(1 for d in rows if d.order.side == OrderSide.BUY)
            s = sum(1 for d in rows if d.order.side == OrderSide.SELL)
            label = arch.replace("_", " ")
            if b > n / 2:
                parts.append(f"most {label}s bought yesterday ({b} of {n})")
            elif s > n / 2:
                parts.append(f"most {label}s sold yesterday ({s} of {n})")
            else:
                parts.append(f"{label}s were mixed yesterday ({b} bought, {s} sold, {n - b - s} held of {n})")
        social["retail_chatter"] = "; ".join(parts) or None
    return social or None


def wallet_block(state: PersonaState) -> dict:
    return {
        "cash_usd": round(state.cash_usd, 2),
        "btc_units": round(state.btc_units, 6),
        "avg_entry": round(state.avg_entry, 2) if state.avg_entry else None,
        "unrealized_pnl_pct": round(state.unrealized_pnl_pct, 2) if state.unrealized_pnl_pct is not None else None,
        "realized_pnl_usd": round(state.realized_pnl_usd, 2),
        "equity_usd": round(state.equity_usd, 2),
        "drawdown_pct": round(state.drawdown_pct, 2),
        "days_in_position": state.days_in_position,
        "losing_streak": state.losing_streak,
        "regret_flag": state.regret_flag,
        "mood": state.mood,
    }


def build_persona_payload(
    persona: Persona,
    state: PersonaState,
    market: dict,
    sentiment: dict,
    digest: dict[str, str | None] | None,
    social: dict | None,
) -> dict:
    traits = persona.traits
    # Plan 019 stage 2: a person with standing orders is told what runs for them in code.
    # The key is present only for people who have them, so older populations' inputs
    # (and their stored hashes) do not move.
    standing = standing_orders_block(effective_reflexes(traits, state))
    return {
        "me": {
            "code": persona.persona_code,
            "archetype": persona.archetype,
            "backstory": traits.get("backstory", ""),
            "loss_tolerance_pct": traits.get("loss_tolerance_pct"),
            "patience_days": traits.get("patience_days"),
            "leverage": traits.get("leverage"),
            "cooling_off": state.losing_streak >= 2,
            # Plan 018: the person's own trigger thresholds, only when they have them.
            **{k: traits[k] for k in TRIGGER_TRAIT_KEYS if k in traits},
            **({"standing_orders": standing} if standing else {}),
        },
        "market": market,
        "sentiment": sentiment,
        "my_pages": pages_for(persona, digest),
        "social": social,
        "wallet": wallet_block(state),
        "my_journal": list(state.journal),
    }


def build_judgement_payload(
    persona: Persona,
    state: PersonaState,
    market: dict,
    sentiment: dict,
    digest: dict[str, str | None] | None,
    feed: list[dict] | None = None,
    experience: list[str] | None = None,
    tool_results: list[dict] | None = None,
    bored: bool = False,
) -> dict:
    """The ten-block user message of the ``decide`` task (plan 019 stage 3). The person's
    own size table, friends and tools ride in ``me``; the standing orders that run for
    them in code are a block of their own; the census chatter of the checklist prompt is
    replaced by the feed (stage 5) and is absent here."""
    traits = persona.traits
    social = traits.get("social") or {}
    return {
        "me": {
            "code": persona.persona_code,
            "archetype": persona.archetype,
            "subtype": persona.subtype,
            "backstory": traits.get("backstory", ""),
            "loss_tolerance_pct": traits.get("loss_tolerance_pct"),
            "patience_days": traits.get("patience_days"),
            "leverage": traits.get("leverage"),
            "cooling_off": state.losing_streak >= 2,
            "bored": bored,                     # stage 5: more quiet days than my patience
            "sizes": traits.get("sizes"),
            "friends": social.get("friends") or {},
            "tools": traits.get("tools"),
        },
        "market": market,
        "sentiment": sentiment,
        "my_pages": pages_for(persona, digest),
        "feed": feed,
        "wallet": wallet_block(state),
        "my_standing_orders": standing_orders_block(effective_reflexes(traits, state)),
        "my_experience": experience,
        "my_journal": list(state.journal),
        "tool_results": tool_results,
    }


class JudgementStack:
    """The texts of one population's home folders, loaded once per run, and the
    six-layer system prompt they assemble for each person (plan 019 stage 3)."""

    def __init__(self, population_id: str) -> None:
        self.population_id = population_id
        self.homes = {h.spec.code: h for h in load_population_homes(population_id)}
        self.common = load_common()
        self.task = load_task("decide")
        self.tasks = {"decide": self.task, "talk": load_task("talk"), "reflect": load_task("reflect")}
        self.card_overrides: dict[str, str] = {}      # agency gate: card swaps

    def uses_judgement(self, persona: Persona) -> bool:
        """A person decides by judgement when they have a home, a conviction -> size table
        (a person without one cannot be asked for a conviction: ``btc-v1`` keeps the
        checklist) and their archetype is switched on."""
        return (
            persona.home_path is not None
            and persona.persona_code in self.homes
            and bool(persona.traits.get("sizes"))
            and persona.archetype in JUDGEMENT_ARCHETYPES
        )

    def system_prompt(self, persona: Persona, beliefs: list[str] | None = None, task: str = "decide") -> str:
        home = self.homes[persona.persona_code]
        card = self.card_overrides.get(persona.persona_code, home.card)
        return assemble_system_prompt(
            self.common, load_archetype_base(persona.archetype),
            load_subtype(persona.archetype, home.spec.subtype), card, beliefs, home.voice, self.tasks[task],
        )


def tools_of(persona: Persona) -> Tools | None:
    """The person's tool budgets from their yaml (``traits["tools"]``), or None."""
    block = persona.traits.get("tools")
    return Tools.model_validate(block) if block else None


def _live_searcher():
    """Live runs only: each person's ladder (their own provider, then Tavily, TinyFish and
    Keenable) over Tavily directly and Treg for the rest (``persona_tools.make_searcher``).
    None when neither key is configured: the tool says 'unavailable'."""
    try:
        from core.config.settings import settings

        tavily = treg = None
        if settings.tavily_api_key:
            from infra.services.tavily_service import TavilyService
            tavily = TavilyService()
        if settings.treg_api_key:
            from infra.services.treg_service import TregService
            treg = TregService()
        if tavily is None and treg is None:
            return None
        return make_searcher(treg=treg, tavily=tavily)
    except Exception:  # noqa: BLE001 - no search is a disclosed absence, never a crash
        return None


def load_judgement_stack(population_id: str) -> JudgementStack | None:
    """The stack for a population with home folders; None for one minted from the RNG stream."""
    return JudgementStack(population_id) if list_codes(population_id) else None


def market_block(day: date, prices: list[DailyPrice]) -> tuple[dict, float] | None:
    """Market snapshot for ``day`` from stored closes up to and including it."""
    window = [p for p in prices if p.date <= day]
    if not window or window[-1].date != day:
        return None
    latest = window[-1]
    closes = [p.close for p in window]
    prev7 = next((p for p in reversed(window) if p.date <= day - timedelta(days=7)), None)
    chg7 = (latest.close - prev7.close) / prev7.close * 100 if prev7 and prev7.close else None
    rsi = latest_rsi(closes)
    stats = build_market_stats(closes[-30:])
    return (
        {
            "date": day.isoformat(),
            "close": round(latest.close, 2),
            "price_change_24h_pct": round(latest.price_change_pct, 2),
            "price_change_7d_pct": round(chg7, 2) if chg7 is not None else None,
            "rsi": round(rsi, 1) if rsi is not None else None,
            "volatility": round(latest.volatility, 2),
            "vol_regime": stats.vol_regime if stats else "unknown",
        },
        latest.close,
    )


def sentiment_block(row: DailySentiment | None) -> dict:
    if row is None:
        return dict.fromkeys(SENTIMENT_KEYS)
    return {
        "overall": row.overall_sentiment,
        "trader": row.trader_sentiment,
        "bitcoin": row.bitcoin_sentiment,
        "fed": row.fed_sentiment,
        "politics": row.politics_sentiment,
    }


def _in_order(stored: dict, keys: tuple[str, ...]) -> dict:
    """``stored`` with ``keys`` first in that order, then anything else as stored."""
    return {**{k: stored[k] for k in keys if k in stored}, **{k: v for k, v in stored.items() if k not in keys}}


# ── the checklist audit (plan 019 stage 0; pure) ─────────────────────────────

def audit_day(
    record: CrowdRunRecord,
    personas: list[Persona],
    day_records: list[PersonaDayRecord],
    payloads: dict[str, dict],
    version: str = CURRENT_RULE_VERSION,
) -> CrowdRunAudit:
    """Check every decision against the fixed rule table on the exact payload the
    person saw, and count who could trade at all. No model, no I/O."""
    by_code = {p.persona_code: p for p in personas}
    items = []
    cash = equity = 0.0
    for d in day_records:
        persona = by_code[d.persona_code]
        spec = personal_spec(ARCHETYPE_SPECS[persona.archetype], persona.traits)
        can_buy, can_sell = order_capacity(d.state_before, spec, record.close)
        cash += d.state_before.cash_usd
        equity += d.state_before.cash_usd + d.state_before.btc_units * record.close
        items.append(
            audit_decision(
                d.persona_code, d.archetype, d.model, payloads[d.persona_code],
                d.decision.trigger, d.decision.action, d.decision.is_fallback,
                can_buy, can_sell, version, order_source=d.decision.order_source,
            )
        )
    return audit_run(
        record.run_id, record.population_id, record.symbol, record.simulation_date,
        items, cash, equity, version,
    )


def rebuild_payloads(
    record: CrowdRunRecord,
    personas: list[Persona],
    day_records: list[PersonaDayRecord],
    yesterday: dict[str, PersonaDayRecord],
    digest: dict[str, str | None] | None,
) -> dict[str, dict]:
    """The inputs a stored run's people saw, rebuilt from stored rows: wallet before,
    the run's market and sentiment, the stored paper, and social signals from the
    previous run. Used to audit runs stored before the audit existed; comparing
    ``sha256(build_persona_user_prompt(...))`` with ``input_hash`` says whether the
    rebuild is byte-identical (traits added later, e.g. by plan 018, change it)."""
    by_code = {p.persona_code: p for p in personas}
    market = _in_order(record.payload.get("market") or {}, MARKET_KEYS)
    sentiment = _in_order(record.payload.get("sentiment") or {}, SENTIMENT_KEYS)
    return {
        d.persona_code: build_persona_payload(
            by_code[d.persona_code], d.state_before, market, sentiment, digest,
            social_for(by_code[d.persona_code], yesterday, by_code),
        )
        for d in day_records
    }


# ── the analyst (explains the numbers, never votes) ──────────────────────────

MAX_NOTABLE_JOURNALS = 8


def build_analyst_payload(
    record: CrowdRunRecord,
    day_records: list[PersonaDayRecord],
    digest: dict[str, str | None] | None,
    previous: CrowdRunRecord | None,
) -> dict:
    """The analyst sees the ledger's numbers and one-line headlines, nothing else."""
    by_arch: dict[str, list[PersonaDayRecord]] = {}
    for d in day_records:
        by_arch.setdefault(d.archetype, []).append(d)
    dollars = {c["archetype"]: c for c in cohort_flows([(d.archetype, d.order) for d in day_records])}
    cohorts = []
    for arch in sorted(by_arch):
        rows = by_arch[arch]
        pnls = [r.state_after.unrealized_pnl_pct for r in rows if r.state_after.unrealized_pnl_pct is not None]
        moods: dict[str, int] = {}
        for r in rows:
            moods[r.state_after.mood] = moods.get(r.state_after.mood, 0) + 1
        cohorts.append(
            {
                "archetype": arch,
                "n": len(rows),
                "buys": sum(1 for r in rows if r.order.side == OrderSide.BUY),
                "sells": sum(1 for r in rows if r.order.side == OrderSide.SELL),
                "holds": sum(1 for r in rows if r.order.side == OrderSide.HOLD),
                # Dollars per cohort (2026-09-21): without these the analyst
                # attributed the crowd's total sell_usd to one cohort.
                "buy_usd": dollars[arch]["buy_usd"],
                "sell_usd": dollars[arch]["sell_usd"],
                "net_usd": dollars[arch]["net_usd"],
                "equity_usd": round(sum(r.state_after.equity_usd for r in rows), 2),
                "avg_unrealized_pnl_pct": round(sum(pnls) / len(pnls), 2) if pnls else None,
                "moods": moods,
            }
        )
    acted = [d for d in day_records if d.order.side != OrderSide.HOLD and d.decision.journal]
    held = [d for d in day_records if d.order.side == OrderSide.HOLD and d.decision.journal]
    notable = (acted + held)[:MAX_NOTABLE_JOURNALS]
    market = record.payload.get("market", {})
    sentiment = record.payload.get("sentiment", {})
    return {
        "date": record.simulation_date.isoformat(),
        "symbol": record.symbol,
        "mode": record.mode,
        "market": market,
        "sentiment": sentiment,
        "newspaper_headlines": (
            {k: headline_of(v) for k, v in digest.items() if v} if digest else None
        ),
        "flows": {
            "buy_usd": record.buy_usd, "sell_usd": record.sell_usd,
            "net_flow_usd": record.net_flow_usd, "gross_flow_usd": record.gross_flow_usd,
            "crowd_equity_usd": record.crowd_equity_usd, "flow_ratio": record.flow_ratio,
            "activity_ratio": record.activity_ratio, "heads_total": record.n_personas, "heads_buy": record.heads_buy,
            "heads_sell": record.heads_sell, "heads_hold": record.heads_hold, "heads_asleep": record.heads_asleep,
            "headcount_herding": record.headcount_herding, "capital_herding": record.capital_herding,
            "verdict": record.verdict, "verdict_margin": record.verdict_margin,
            # flow_ratio / verdict_margin, precomputed so the note can state
            # conviction without doing arithmetic (hard rule 1).
            "flow_multiple": (
                round(abs(record.flow_ratio) / record.verdict_margin, 1) if record.verdict_margin else None
            ),
        },
        "market_maker": {
            "inventory_btc": round(record.market_maker.inventory_btc, 6),
            "cash_usd": record.market_maker.cash_usd,
            "equity_usd": record.market_maker.equity_usd,
            "fee_income_usd": record.market_maker.fee_income_usd,
            "equity_change_usd": round(
                record.market_maker.equity_usd - (previous.market_maker.equity_usd if previous else 0.0), 2
            ),
            # The side the book took today, precomputed (2026-10-24): left to infer it, the
            # analyst wrote "the book bought nothing" on a day the crowd sold and the book bought.
            "inventory_change_btc": round(
                record.market_maker.inventory_btc - (previous.market_maker.inventory_btc if previous else 0.0), 6
            ),
        },
        "forced_flows": [f.model_dump(mode="json") for f in record.forced_flows],
        "trap_side": record.trap_side,
        # Plan 019 stage 2: orders no model placed, and the cash that arrived today.
        "reflex_fills": list(record.payload.get("reflex_fills") or []),
        "deposits_usd": record.deposits_usd,
        "cohorts": cohorts,
        "notable_journals": [
            {"code": d.persona_code, "archetype": d.archetype, "action": d.order.side.value,
             "trigger": d.decision.trigger, "read": d.decision.read, "conviction": d.decision.conviction,
             "journal": d.decision.journal}
            for d in notable
        ],
        # Plan 019 stage 3: what the awake people thought, beside what their money did.
        "belief": record.payload.get("belief"),
        # Plan 019 stage 5: what they said, in their words.
        "top_posts": list(record.payload.get("top_posts") or []),
        "yesterday": (
            {"date": previous.simulation_date.isoformat(), "verdict": previous.verdict,
             "net_flow_usd": previous.net_flow_usd, "heads_buy": previous.heads_buy,
             "heads_sell": previous.heads_sell, "heads_hold": previous.heads_hold,
             "mm_equity_usd": previous.market_maker.equity_usd}
            if previous else None
        ),
        "warnings": list(record.warnings),
    }


@traceable(
    run_type="chain",
    name="analyst_note",
    tags=["crowd", "analyst"],
    process_inputs=lambda d: {"date": str(getattr(d.get("record"), "simulation_date", "")),
                              "n_people": len(d.get("day_records") or []),
                              "has_previous": d.get("previous") is not None},
    process_outputs=lambda out: {"is_fallback": out[0].is_fallback, "model": out[0].model,
                                 "cost_usd": out[1]} if isinstance(out, tuple) else out,
)
async def narrate_day(
    record: CrowdRunRecord,
    day_records: list[PersonaDayRecord],
    digest: dict[str, str | None] | None,
    previous: CrowdRunRecord | None,
    service: CrowdAnalystService | None = None,
) -> tuple[CrowdNarrative, float]:
    """One analyst call. Never raises: a failed call returns an empty narrative
    flagged ``is_fallback`` with the reason, and the day is still stored."""
    svc = service or CrowdAnalystService(AI_SETTINGS.CROWD_ANALYST_CONFIG)
    prompt = build_crowd_analyst_prompt(build_analyst_payload(record, day_records, digest, previous))
    try:
        narrative = await svc.execute(prompt)
    except Exception as exc:  # noqa: BLE001 - the numbers are already final
        logger.warning({"message": "crowd_analyst_failed", "date": str(record.simulation_date), "error": str(exc)[:300]})
        return CrowdNarrative(is_fallback=True, fallback_reason=str(exc)[:200], model=svc.config.model), 0.0
    getter = getattr(svc.config.service, "get_last_usage", None)
    usage = (getter() if callable(getter) else None) or {}
    cost = estimate_cost_usd(
        f"{provider_of(svc.config.service)}:{svc.config.model}",
        int(usage.get("input_tokens") or 0),
        int(usage.get("output_tokens") or 0),
    )
    return narrative, cost


# ── the evening group round (plan 019 stage 5) ───────────────────────────────

EVENING_SPEAKERS_PER_GROUP = 3


def talk_service_factory(persona: Persona, stack) -> PersonaTalkService:
    """The ``talk`` service for one person: their decide model, the stack with the talk task.
    Module-level so hermetic tests replace it; the evening round is otherwise a paid call."""
    config = AI_SETTINGS.persona_config(persona.model_key)
    if persona.reasoning_effort:
        config = config.model_copy(update={"reasoning_effort": persona.reasoning_effort})
    return PersonaTalkService(config, stack.system_prompt(persona, task="talk"))


async def _evening_round(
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
) -> float:
    """After the close, up to ``EVENING_SPEAKERS_PER_GROUP`` awake members of each group
    (seeded choice) write one message each with the ``talk`` task. Words only; appended to
    ``messages`` as ``kind="group"`` for tomorrow's feed. Returns the estimated cost."""
    if not judging or stack is None:
        return 0.0
    by_code = {p.persona_code: p for p in personas}
    groups = group_members({c: socials.get(c) for c in judging})
    todays_posts = [m for m in messages if m.kind == "post"]
    cost = 0.0
    for group, members in groups.items():
        awake = [c for c in members if c in results and c not in asleep and not results[c].decision.is_fallback]
        rng = random.Random(f"{population_id}:{day.isoformat()}:{group}")
        speakers = sorted(rng.sample(awake, min(EVENING_SPEAKERS_PER_GROUP, len(awake))))
        thread = [{"from": m.sender, "text": m.text, "when": "today" if m.kind == "post" else "yesterday"}
                  for m in todays_posts if m.sender in members]
        for code in speakers:
            p = by_code[code]
            decision = results[code].decision
            payload = {
                "me": {"code": code, "archetype": p.archetype, "subtype": p.subtype},
                "group": {"name": group, "members": members},
                "thread": thread,
                "my_decision_today": {"action": decision.action.value, "read": decision.read,
                                      "read_note": decision.read_note, "journal": decision.journal},
                "market": market,
            }
            try:
                service = (service_factory or (lambda person: talk_service_factory(person, stack)))(p)
                reply = await service.execute(build_talk_user_prompt(payload))
                usage = service.last_usage() if hasattr(service, "last_usage") else {}
                cost += estimate_cost_usd(p.model_key, int(usage.get("input_tokens") or 0), int(usage.get("output_tokens") or 0))
                messages.append(PersonaMessage(simulation_date=day, round="evening", sender=code, kind="group",
                                               recipient=group, text=reply.text))
                thread.append({"from": code, "text": reply.text, "when": "tonight"})
            except Exception as exc:  # noqa: BLE001 - a silent member is not a lost day
                logger.info({"message": "persona_talk_skipped", "persona": code, "group": group, "error": str(exc)[:160]})
    return round(cost, 6)


# ── the Sunday reflection (plan 019 stage 6) ─────────────────────────────────


def reflect_service_factory(persona: Persona, stack) -> PersonaReflectService:
    """The ``reflect`` service for one person. Module-level so hermetic tests replace it."""
    config = AI_SETTINGS.persona_config(persona.model_key)
    if persona.reasoning_effort:
        config = config.model_copy(update={"reasoning_effort": persona.reasoning_effort})
    return PersonaReflectService(config, stack.system_prompt(persona, task="reflect"))


async def _reflect_round(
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
) -> tuple[list[PersonaBelief], float]:
    """Every awake judging person with at least one fact rewrites their beliefs for the
    week. A belief not written from one of their facts is dropped by the service; an
    empty or failed reflection keeps last week's rows. Returns the rows and the cost."""
    after = {d.persona_code: d for d in day_records}
    out: list[PersonaBelief] = []
    cost = 0.0
    for p in personas:
        code = p.persona_code
        facts = experience.get(code) or []
        if code not in judging or code in asleep or not facts:
            continue
        if code in results and results[code].decision.is_fallback:
            continue
        payload = {
            "me": {"code": code, "archetype": p.archetype, "subtype": p.subtype},
            "my_experience": facts,
            "my_beliefs": [b.text for b in beliefs_now.get(code, [])] or None,
            "my_journal": list(after[code].state_after.journal) if code in after else [],
            "week": {"date": day.isoformat(), "close": market.get("close"),
                     "price_change_7d_pct": market.get("price_change_7d_pct")},
        }
        try:
            service = reflect_service_factory(p, stack)
            reply = await service.execute(build_reflect_user_prompt(payload))
            usage = service.last_usage() if hasattr(service, "last_usage") else {}
            cost += estimate_cost_usd(p.model_key, int(usage.get("input_tokens") or 0), int(usage.get("output_tokens") or 0))
            for b in reply.beliefs:
                out.append(PersonaBelief(persona_code=code, simulation_date=day, text=b.text, from_fact=b.from_fact,
                                         note=reply.note or None))
        except Exception as exc:  # noqa: BLE001 - last week's beliefs stand
            logger.info({"message": "persona_reflect_skipped", "persona": code, "error": str(exc)[:160]})
    return out, round(cost, 6)


# ── the chain ────────────────────────────────────────────────────────────────

@traceable(run_type="chain", name="population", tags=["crowd"], process_inputs=drop_store,
           process_outputs=lambda ps: {"n_personas": len(ps)})
async def ensure_population(
    store: IDataStore, population_id: str, symbol: str, seed: int = 42
) -> list[Persona]:
    """The stored roster; minted on first use. A population with home folders
    (plan 019 stage 1, e.g. ``btc-v2``) is synced from them; one without (``btc-v1``
    and test populations) is built from the RNG stream as before."""
    personas = await store.fetch_personas(population_id)
    if personas:
        return personas
    if list_codes(population_id):
        report = await sync_population(store, population_id, symbol, apply=True)
        personas = await store.fetch_personas(population_id)
        logger.info("population_synced id=%s symbol=%s %s", population_id, symbol, report.summary())
        return personas
    personas = build_population(population_id, symbol, seed=seed)
    await store.upsert_personas(personas)
    logger.info("population_minted id=%s symbol=%s n=%d", population_id, symbol, len(personas))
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
    population_id: str = "btc-v1",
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

    personas = await ensure_population(store, population_id, symbol, seed=seed)
    personas_by_code = {p.persona_code: p for p in personas}
    stack = load_judgement_stack(population_id)
    judging = {p.persona_code for p in personas if stack is not None and stack.uses_judgement(p)}

    prices = await store.fetch_prices(symbol, day - timedelta(days=LOOKBACK_DAYS), day)
    built = market_block(day, prices)
    if built is None:
        logger.warning("crowd_day_no_close symbol=%s date=%s", symbol, day)
        return None
    market, close = built
    if market["rsi"] is None:
        warnings.append("RSI unavailable — fewer than 15 closes in the window")

    sentiments = await store.fetch_sentiments(symbol, day, day)
    sentiment = sentiment_block(sentiments[-1] if sentiments else None)
    if not sentiments:
        warnings.append("No sentiment row for the day — sentiment fields are null")

    papers = await store.fetch_newspapers(symbol, day, day)
    digest = digest_or_none(papers[-1] if papers else None)
    if digest is None:
        warnings.append("No newspaper for the day — my_pages is null for everyone")
    else:
        missing = [k for k, v in digest.items() if v is None]
        if missing:
            warnings.append(f"Newspaper sections unavailable: {', '.join(sorted(missing))}")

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
    # arrives today on a schedule (plan 019 stage 2), then run the reflexes.
    states_before: dict[str, PersonaState] = {}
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
            state = disarm_reflex(state, fill.name)
            fills[p.persona_code] = PersonaCallResult(fill.decision, "", 0.0, 0, 0, 0.0)
        states_before[p.persona_code] = state

    # Plan 019 stage 5: who looks today. A seeded draw per person and day; a losing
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
    rounds = {p.persona_code: str(p.traits.get("round") or "B") for p in personas if p.persona_code in judging}
    yesterday_messages: list[PersonaMessage] = []
    if judging:
        try:
            yesterday_messages = await store.fetch_persona_messages(
                population_id, symbol, day - timedelta(days=1), day - timedelta(days=1)
            )
        except Exception as exc:  # noqa: BLE001 - a database without the table still runs
            warnings.append(f"Yesterday's messages could not be read: {exc!r}")

    # Plan 019 stage 6: my own history as facts, and what I wrote on my last reflection.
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

    def judgement_payload(p: Persona, feed: list[dict] | None) -> dict:
        return build_judgement_payload(
            p, states_before[p.persona_code], market, sentiment, digest, feed=feed,
            experience=experience.get(p.persona_code) or None, bored=bored.get(p.persona_code, False),
        )

    payloads = {
        p.persona_code: (
            judgement_payload(p, build_feed(p.persona_code, socials[p.persona_code], [], yesterday_messages))
            if p.persona_code in judging
            else build_persona_payload(
                p, states_before[p.persona_code], market, sentiment, digest,
                social_for(p, yesterday, personas_by_code),
            )
        )
        for p in personas
    }

    # Plan 019 stage 4: the read-only tool snapshot, loaded before any model turn. A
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
            )
            runners[p.persona_code] = ToolRunner(snapshot, p.persona_code)
            schemas[p.persona_code] = tool_schemas(tools, has_feed=True)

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
            return PersonaAgent(p, system_prompt=stack.system_prompt(p, beliefs=mine), judgement=True,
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
            feed = build_feed(p.persona_code, socials[p.persona_code], round_a_messages, yesterday_messages)
            payloads[p.persona_code] = judgement_payload(p, feed)
            if p.persona_code in runners:
                runners[p.persona_code].snap.feed = feed
    results.update(await run_round(round_b, "B"))
    results.update(fills)
    results.update(asleep)
    talk_cost = await _evening_round(
        population_id, day, personas, judging, results, asleep, socials, stack, messages, market, warnings,
    )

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
        spec = personal_spec(ARCHETYPE_SPECS[p.archetype], p.traits)
        after, order = apply_order(states_before[p.persona_code], call.decision, close, spec, day)
        # Plan 019 stage 3: a stop or target the person asked for runs from tomorrow.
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
    matrix = forced_flows(personas, states_after, ARCHETYPE_SPECS, close)
    reflex_fills = [
        {"code": d.persona_code, "name": d.decision.trigger, "source": d.decision.order_source,
         "side": d.order.side.value, "usd": d.order.usd}
        for d in day_records
        if d.decision.order_source in ("reflex", "schedule") and d.order.side != OrderSide.HOLD
    ]
    # Plan 019 stage 6: Sunday reflection. Words about my own week, written from the facts
    # of my ledger; stored as beliefs after the run and read into the stack from Monday.
    new_beliefs: list[PersonaBelief] = []
    reflect_cost = 0.0
    if judging and day.weekday() == 6:
        new_beliefs, reflect_cost = await _reflect_round(
            population_id, day, personas, judging, results, asleep, day_records, experience, beliefs_now, stack, market,
        )

    beliefs = belief_balance([
        (d.decision.read, d.state_after,
         *order_capacity(states_before[d.persona_code], personal_spec(ARCHETYPE_SPECS[d.archetype], personas_by_code[d.persona_code].traits), close))
        for d in day_records
    ])
    n_fallback = sum(1 for r in results.values() if r.decision.is_fallback)
    n_ungrounded = sum(1 for r in results.values() if r.decision.fallback_reason.startswith("ungrounded"))
    if n_fallback - n_ungrounded:
        warnings.append(f"{n_fallback - n_ungrounded} persona call(s) failed and were recorded as HOLD (is_fallback)")
    if n_ungrounded:
        warnings.append(f"{n_ungrounded} judgement answer(s) cited evidence that is not in the input and were recorded as HOLD")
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
            "cost_usd": round(sum(d.cost_usd for d in day_records) + talk_cost + reflect_cost, 6),
            "warnings": warnings,
            "payload": {
                "market": market,
                "sentiment": sentiment,
                "newspaper_sections_present": sorted(k for k, v in (digest or {}).items() if v),
                "cohort_flows": cohort_flows([(d.archetype, d.order) for d in day_records]),
                # Plan 019 stage 7: the same table by sub-type (folder-minted people only).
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
                "n_searches": sum(1 for r in runners.values() for c in r.calls if c.tool == "web_search" and c.ok),
                "impact_coefficient": impact_coefficient,
                "fee_bps": 10.0,
                "seed": seed,
            },
        }
    )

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

    try:
        await store.append_crowd_run(record, day_records)
    except Exception as exc:  # noqa: BLE001 - the calls are already paid for
        logger.warning("crowd_persist_failed symbol=%s date=%s: %r", symbol, day, exc)
        return record.model_copy(update={"warnings": warnings + [f"NOT STORED: {exc!r}"]})

    # Plan 019 stage 4: the tool calls, appended after the run; a failure is a warning.
    tool_calls = [
        c.model_copy(update={"run_id": record.run_id, "population_id": population_id, "persona_code": code,
                             "symbol": symbol, "simulation_date": day})
        for code, runner in runners.items() for c in runner.calls
    ]
    if tool_calls:
        try:
            await store.append_persona_tool_calls(tool_calls)
        except Exception as exc:  # noqa: BLE001 - the run is stored; the calls are telemetry for replays
            logger.warning("crowd_tool_calls_persist_failed symbol=%s date=%s: %r", symbol, day, exc)

    # Plan 019 stage 5: the day's words, appended after the run; a failure is a warning.
    if messages:
        try:
            await store.append_persona_messages([
                m.model_copy(update={"run_id": record.run_id, "population_id": population_id, "symbol": symbol})
                for m in messages
            ])
        except Exception as exc:  # noqa: BLE001 - words are telemetry for tomorrow's feed
            logger.warning("crowd_messages_persist_failed symbol=%s date=%s: %r", symbol, day, exc)

    # Plan 019 stage 6: the Sunday beliefs, appended after the run; a failure is a warning.
    if new_beliefs:
        try:
            await store.append_persona_beliefs([
                b.model_copy(update={"run_id": record.run_id, "population_id": population_id, "symbol": symbol})
                for b in new_beliefs
            ])
        except Exception as exc:  # noqa: BLE001 - beliefs are words; the day's numbers are stored
            logger.warning("crowd_beliefs_persist_failed symbol=%s date=%s: %r", symbol, day, exc)

    # Plan 019 stage 0: derived, so it is written after the run and never sinks it.
    try:
        audit = audit_day(record, personas, day_records, payloads)
        await store.upsert_crowd_run_audit(audit)
        logger.info(
            "crowd_audit_done date=%s rule=%s match=%s/%s can_buy=%d can_sell=%d",
            day, audit.rule_version, audit.n_match, audit.n_evaluated, audit.n_can_buy, audit.n_can_sell,
        )
    except Exception as exc:  # noqa: BLE001 - the run is stored; the audit can be backfilled
        logger.warning("crowd_audit_failed symbol=%s date=%s: %r", symbol, day, exc)

    logger.info(
        "crowd_day_done symbol=%s date=%s mode=%s verdict=%s net=%.0f gross=%.0f heads=%d/%d/%d asleep=%d "
        "reflex=%d deposits=%.0f belief=%s messages=%d fallback=%d cost=$%.4f",
        symbol, day, mode, record.verdict, record.net_flow_usd, record.gross_flow_usd,
        record.heads_buy, record.heads_sell, record.heads_hold, record.heads_asleep, record.n_reflex_orders,
        record.deposits_usd, record.belief_balance, len(messages), n_fallback, record.cost_usd,
    )
    return record
