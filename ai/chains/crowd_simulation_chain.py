"""The ledgered crowd chain (plan 015): one population, one symbol, one day.

    load population (or mint it) -> load prices / sentiment / paper / yesterday's
    wallets -> mark to market -> build 7-block inputs -> N persona calls in parallel
    -> apply orders (ledger) -> aggregate flows, market-maker book, payoff matrix,
    verdict -> append crowd_run + persona_days.

Only the persona calls touch a model. No DB session is open across them.

Modes: ``live`` when ``day`` is today (the paper was created by the daily cron);
``replay`` for any past day — the paper stored *on that day* is read back, no search
runs, so no hindsight enters. The chain never creates a paper.
"""
from __future__ import annotations

import asyncio
from datetime import date, datetime, timedelta

from ai.agents.simulation.persona_agent import PersonaAgent
from ai.chains.daily_newspaper_chain import digest_or_none
from ai.chains.financial_simulation_chain import _build_market_stats
from ai.config.ai_settings import AI_SETTINGS
from ai.config.crowd_config import ARCHETYPE_SPECS, RETAIL_ARCHETYPES
from ai.schemas.simulation.personality import FinancialPersonalityType
from ai.services.crowd.population_builder import build_population
from core.analytics import latest_rsi
from core.crowd import (
    DEFAULT_IMPACT_COEFFICIENT,
    DEFAULT_VERDICT_MARGIN,
    aggregate_flows,
    apply_order,
    crowd_implied_move_pct,
    forced_flows,
    initial_state,
    mark_to_market,
    trap_side,
    update_market_maker,
    verdict_from_flow,
)
from core.domain.crowd import (
    CrowdRunRecord,
    MarketMakerBook,
    OrderSide,
    Persona,
    PersonaDayRecord,
    PersonaState,
    ReadDepth,
)
from core.domain.entities import DailyPrice, DailySentiment
from core.domain.repositories import IDataStore
from infra.libs.logger import get_logger

logger = get_logger("ai.chains.crowd_simulation")

LOOKBACK_DAYS = 40          # enough closes for RSI(14) and the vol regime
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
    return {
        "me": {
            "code": persona.persona_code,
            "archetype": persona.archetype,
            "backstory": traits.get("backstory", ""),
            "loss_tolerance_pct": traits.get("loss_tolerance_pct"),
            "patience_days": traits.get("patience_days"),
            "leverage": traits.get("leverage"),
            "cooling_off": state.losing_streak >= 2,
        },
        "market": market,
        "sentiment": sentiment,
        "my_pages": pages_for(persona, digest),
        "social": social,
        "wallet": wallet_block(state),
        "my_journal": list(state.journal),
    }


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
    stats = _build_market_stats(closes[-30:])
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
        return {"overall": None, "trader": None, "bitcoin": None, "fed": None, "politics": None}
    return {
        "overall": row.overall_sentiment,
        "trader": row.trader_sentiment,
        "bitcoin": row.bitcoin_sentiment,
        "fed": row.fed_sentiment,
        "politics": row.politics_sentiment,
    }


# ── the chain ────────────────────────────────────────────────────────────────

async def ensure_population(
    store: IDataStore, population_id: str, symbol: str, seed: int = 42
) -> list[Persona]:
    personas = await store.fetch_personas(population_id)
    if personas:
        return personas
    personas = build_population(population_id, symbol, seed=seed)
    await store.upsert_personas(personas)
    logger.info("population_minted id=%s symbol=%s n=%d", population_id, symbol, len(personas))
    return personas


async def run_crowd_day(
    symbol: str,
    day: date,
    store: IDataStore,
    population_id: str = "btc-v1",
    seed: int = 42,
    verdict_margin: float = DEFAULT_VERDICT_MARGIN,
    impact_coefficient: float = DEFAULT_IMPACT_COEFFICIENT,
    concurrency: int | None = None,
) -> CrowdRunRecord | None:
    """Run one day and append it. Returns the record, or None when the day has no close."""
    mode = "live" if day == date.today() else "replay"
    warnings: list[str] = []

    personas = await ensure_population(store, population_id, symbol, seed=seed)
    personas_by_code = {p.persona_code: p for p in personas}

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

    # Wake everyone up: value yesterday's wallet at today's close.
    states_before: dict[str, PersonaState] = {}
    for p in personas:
        prev = previous.get(p.persona_code)
        if prev is None:
            states_before[p.persona_code] = initial_state(p, close)
        else:
            states_before[p.persona_code] = mark_to_market(prev.state_after, close, day)

    payloads = {
        p.persona_code: build_persona_payload(
            p, states_before[p.persona_code], market, sentiment, digest,
            social_for(p, yesterday, personas_by_code),
        )
        for p in personas
    }

    # ── the only paid step: N persona calls, no DB session open ──────────────
    sem = asyncio.Semaphore(concurrency or AI_SETTINGS.PERSONA_CONCURRENCY_LIMIT)
    agents = {p.persona_code: PersonaAgent(p) for p in personas}

    async def one(code: str):
        async with sem:
            return code, await agents[code].run(payloads[code])

    started = datetime.utcnow()
    results = dict(await asyncio.gather(*(one(p.persona_code) for p in personas)))
    for agent in agents.values():
        await agent.aclose()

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
        spec = ARCHETYPE_SPECS[p.archetype]
        after, order = apply_order(states_before[p.persona_code], call.decision, close, spec, day)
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
                tokens_out=call.tokens_out, cost_usd=call.cost_usd,
            )
        )

    flows = aggregate_flows(orders, states_after)
    book = update_market_maker(book, orders, close)
    matrix = forced_flows(personas, states_after, ARCHETYPE_SPECS, close)
    n_fallback = sum(1 for r in results.values() if r.decision.is_fallback)
    if n_fallback:
        warnings.append(f"{n_fallback} persona call(s) failed and were recorded as HOLD (is_fallback)")

    record = run_id_record.model_copy(
        update={
            "n_personas": len(personas),
            "n_called": len(personas) - n_fallback,
            "n_fallback": n_fallback,
            **flows,
            "crowd_implied_move_pct": crowd_implied_move_pct(flows["flow_ratio"], impact_coefficient),
            "verdict": verdict_from_flow(flows["flow_ratio"], verdict_margin),
            "verdict_margin": verdict_margin,
            "market_maker": book,
            "forced_flows": matrix,
            "trap_side": trap_side(matrix, flows["crowd_equity_usd"]),
            "cost_usd": round(sum(r.cost_usd for r in results.values()), 6),
            "warnings": warnings,
            "payload": {
                "market": market,
                "sentiment": sentiment,
                "newspaper_sections_present": sorted(k for k, v in (digest or {}).items() if v),
                "impact_coefficient": impact_coefficient,
                "fee_bps": 10.0,
                "seed": seed,
            },
        }
    )

    try:
        await store.append_crowd_run(record, day_records)
    except Exception as exc:  # noqa: BLE001 - the calls are already paid for
        logger.warning("crowd_persist_failed symbol=%s date=%s: %r", symbol, day, exc)
        return record.model_copy(update={"warnings": warnings + [f"NOT STORED: {exc!r}"]})

    logger.info(
        "crowd_day_done symbol=%s date=%s mode=%s verdict=%s net=%.0f gross=%.0f heads=%d/%d/%d fallback=%d cost=$%.4f",
        symbol, day, mode, record.verdict, record.net_flow_usd, record.gross_flow_usd,
        record.heads_buy, record.heads_sell, record.heads_hold, n_fallback, record.cost_usd,
    )
    return record
