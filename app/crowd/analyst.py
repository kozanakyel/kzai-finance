"""The analyst note: one model call that explains the day's numbers and never votes.

The analyst sees the ledger's numbers and one-line headlines, nothing else. A failed call
leaves the numbers untouched: the day is stored with an empty note flagged ``is_fallback``.
"""
from __future__ import annotations

from app.config.ai_settings import AI_SETTINGS
from app.config.pricing import estimate_cost_usd
from app.crowd.analyst_prompt import build_crowd_analyst_prompt
from app.crowd.analyst_service import CrowdAnalystService
from app.crowd.models import CrowdRunRecord
from app.crowd.narrative import CrowdNarrative
from app.finance.flows import cohort_flows
from app.finance.models import OrderSide
from app.infra.services.tracing import provider_of, traceable
from app.market.assets import get_asset
from app.people.models import PersonaDayRecord
from app.shared.logger import get_logger
from app.society.memory import is_notable
from app.society.patterns import DayStory, story_facts

logger = get_logger("app.crowd.analyst")




def build_analyst_payload(
    record: CrowdRunRecord,
    day_records: list[PersonaDayRecord],
    digest: dict[str, str | None] | None,
    previous: CrowdRunRecord | None,
) -> dict:
    """The analyst sees the ledger's numbers, the day's newspaper sections in full, every
    journal line and every post."""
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
    notable = acted + held
    market = record.payload.get("market", {})
    sentiment = record.payload.get("sentiment", {})
    return {
        "date": record.simulation_date.isoformat(),
        "symbol": record.symbol,
        "asset": get_asset(record.symbol).prompt_block(),
        "mode": record.mode,
        "market": market,
        "sentiment": sentiment,
        "newspaper_headlines": (
            {k: v for k, v in digest.items() if v} if digest else None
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
            "inventory_units": round(record.market_maker.inventory_units, 6),
            "cash_usd": record.market_maker.cash_usd,
            "equity_usd": record.market_maker.equity_usd,
            "fee_income_usd": record.market_maker.fee_income_usd,
            "equity_change_usd": round(
                record.market_maker.equity_usd - (previous.market_maker.equity_usd if previous else 0.0), 2
            ),
            # The side the book took today, precomputed (2026-10-24): left to infer it, the
            # analyst wrote "the book bought nothing" on a day the crowd sold and the book bought.
            "inventory_change_units": round(
                record.market_maker.inventory_units - (previous.market_maker.inventory_units if previous else 0.0), 6
            ),
        },
        "forced_flows": [f.model_dump(mode="json") for f in record.forced_flows],
        "trap_side": record.trap_side,
        # Orders no model placed, and the cash that arrived today.
        "reflex_fills": list(record.payload.get("reflex_fills") or []),
        "deposits_usd": record.deposits_usd,
        "cohorts": cohorts,
        "notable_journals": [
            {"code": d.persona_code, "archetype": d.archetype, "action": d.order.side.value,
             "trigger": d.decision.trigger, "read": d.decision.read, "conviction": d.decision.conviction,
             "expects_tomorrow": d.decision.outlook_tomorrow, "expects_this_week": d.decision.outlook_week,
             "plan": d.decision.plan or None, "journal": d.decision.journal}
            for d in notable
        ],
        # What the awake people thought, beside what their money did.
        "belief": record.payload.get("belief"),
        # What they said, in their words.
        "top_posts": list(record.payload.get("top_posts") or []),
        "yesterday": (
            {"date": previous.simulation_date.isoformat(), "verdict": previous.verdict,
             "net_flow_usd": previous.net_flow_usd, "heads_buy": previous.heads_buy,
             "heads_sell": previous.heads_sell, "heads_hold": previous.heads_hold,
             "mm_equity_usd": previous.market_maker.equity_usd}
            if previous else None
        ),
        # Patterns checked in code against the ledger (round trips, chased candles, who copied whom).
        "notable_day": (
            is_notable(DayStory.model_validate(record.payload["day_story"])) if record.payload.get("day_story") else False
        ),
        "day_story": (
            story_facts(DayStory.model_validate(record.payload["day_story"]))
            if record.payload.get("day_story") else None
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
    if getattr(svc.config.service, "answered_by_backup", False):
        # Claude could not write it; the note says which model did.
        narrative = narrative.model_copy(update={"model": svc.config.service.answered_model.split(":", 1)[1]})
    cost = estimate_cost_usd(
        f"{provider_of(svc.config.service)}:{narrative.model or svc.config.model}",
        int(usage.get("input_tokens") or 0),
        int(usage.get("output_tokens") or 0),
    )
    return narrative, cost
