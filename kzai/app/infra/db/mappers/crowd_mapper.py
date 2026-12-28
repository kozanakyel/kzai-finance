"""ORM <-> domain mapping for the ledgered crowd tables."""
from __future__ import annotations

from app.crowd.models import CrowdRunAudit, CrowdRunRecord, PersonaRuleAudit
from app.finance.models import ForcedFlow, MarketMakerBook, Order, WalletState
from app.infra.db.models import (
    CrowdRunAuditORM,
    CrowdRunORM,
    PersonaBeliefORM,
    PersonaDayORM,
    PersonaMessageORM,
    PersonaORM,
    PersonaRelationORM,
    PersonaStopViewORM,
    PersonaToolCallORM,
    PersonaWakeORM,
    PersonMemoryORM,
)
from app.people.models import (
    Persona,
    PersonaBelief,
    PersonaDayRecord,
    PersonaDecision,
    PersonaStopView,
    PersonaToolCall,
    PersonMemory,
)
from app.society.models import (
    PersonaMessage,
    PersonaRelation,
    PersonaWake,
)

# ── compat: JSON written before the 2026-11 rename keeps its keys ───────────

_STATE_LEGACY = {"btc_units": "units"}
_ORDER_LEGACY = {"btc": "units"}
_SENTIMENT_LEGACY = {"bitcoin": "asset"}


def _compat(data: dict | None, legacy: dict[str, str]) -> dict:
    """Old key -> new key where the new one is absent. History is never rewritten."""
    out = dict(data or {})
    for old, new in legacy.items():
        if old in out and new not in out:
            out[new] = out.pop(old)
    return out


def _payload_compat(payload: dict | None) -> dict:
    out = dict(payload or {})
    if "sentiment" in out:
        out["sentiment"] = _compat(out["sentiment"], _SENTIMENT_LEGACY)
    return out


# ── personas ────────────────────────────────────────────────────────────────

def persona_orm_to_domain(row: PersonaORM) -> Persona:
    return Persona(
        population_id=row.population_id,
        persona_code=row.persona_code,
        archetype=row.archetype,
        model_provider=row.model_provider,
        model=row.model,
        reasoning_effort=row.reasoning_effort,
        traits=dict(row.traits or {}),
        reads=dict(row.reads or {}),
        sees_whale_alert=row.sees_whale_alert,
        sees_retail_chatter=row.sees_retail_chatter,
        initial_cash_usd=row.initial_cash_usd,
        initial_asset_fraction=row.initial_asset_fraction,
        created_at=row.created_at,
        subtype=row.subtype,
        home_path=row.home_path,
        card_hash=row.card_hash,
    )


def persona_domain_to_orm_dict(p: Persona) -> dict:
    return {
        "population_id": p.population_id,
        "persona_code": p.persona_code,
        "archetype": p.archetype,
        "model_provider": p.model_provider,
        "model": p.model,
        "reasoning_effort": p.reasoning_effort,
        "traits": p.traits,
        "reads": p.reads,
        "sees_whale_alert": p.sees_whale_alert,
        "sees_retail_chatter": p.sees_retail_chatter,
        "initial_cash_usd": p.initial_cash_usd,
        "initial_asset_fraction": p.initial_asset_fraction,
        "created_at": p.created_at,
        "subtype": p.subtype,
        "home_path": p.home_path,
        "card_hash": p.card_hash,
    }


# ── crowd_runs ──────────────────────────────────────────────────────────────

def crowd_run_orm_to_domain(row: CrowdRunORM) -> CrowdRunRecord:
    return CrowdRunRecord(
        run_id=row.run_id,
        population_id=row.population_id,
        symbol=row.symbol,
        simulation_date=row.simulation_date,
        generated_at=row.generated_at,
        mode=row.mode,
        close=row.close,
        n_personas=row.n_personas,
        n_called=row.n_called,
        n_fallback=row.n_fallback,
        n_reflex_orders=row.n_reflex_orders or 0,
        deposits_usd=row.deposits_usd or 0.0,
        buy_usd=row.buy_usd,
        sell_usd=row.sell_usd,
        net_flow_usd=row.net_flow_usd,
        gross_flow_usd=row.gross_flow_usd,
        crowd_equity_usd=row.crowd_equity_usd,
        flow_ratio=row.flow_ratio,
        activity_ratio=row.activity_ratio,
        heads_buy=row.heads_buy,
        heads_sell=row.heads_sell,
        heads_hold=row.heads_hold,
        heads_asleep=row.heads_asleep or 0,
        headcount_herding=row.headcount_herding,
        capital_herding=row.capital_herding,
        crowd_implied_move_pct=row.crowd_implied_move_pct,
        verdict=row.verdict,
        verdict_margin=row.verdict_margin,
        belief_balance=row.belief_balance,
        pent_up_buy_usd=row.pent_up_buy_usd,
        pent_up_sell_usd=row.pent_up_sell_usd,
        market_maker=MarketMakerBook(
            inventory_units=row.mm_inventory_units,
            cash_usd=row.mm_cash_usd,
            equity_usd=row.mm_equity_usd,
            fee_income_usd=row.mm_fee_income_usd,
        ),
        forced_flows=None if row.forced_flows is None else [ForcedFlow(**f) for f in row.forced_flows],
        trap_side=row.trap_side,
        cost_usd=row.cost_usd,
        warnings=list(row.warnings or []),
        payload=_payload_compat(row.payload),
    )


def crowd_run_domain_to_orm_dict(r: CrowdRunRecord) -> dict:
    return {
        "run_id": r.run_id,
        "population_id": r.population_id,
        "symbol": r.symbol,
        "simulation_date": r.simulation_date,
        "generated_at": r.generated_at,
        "mode": r.mode,
        "close": r.close,
        "n_personas": r.n_personas,
        "n_called": r.n_called,
        "n_fallback": r.n_fallback,
        "n_reflex_orders": r.n_reflex_orders,
        "deposits_usd": r.deposits_usd,
        "buy_usd": r.buy_usd,
        "sell_usd": r.sell_usd,
        "net_flow_usd": r.net_flow_usd,
        "gross_flow_usd": r.gross_flow_usd,
        "crowd_equity_usd": r.crowd_equity_usd,
        "flow_ratio": r.flow_ratio,
        "activity_ratio": r.activity_ratio,
        "heads_buy": r.heads_buy,
        "heads_sell": r.heads_sell,
        "heads_hold": r.heads_hold,
        "heads_asleep": r.heads_asleep,
        "headcount_herding": r.headcount_herding,
        "capital_herding": r.capital_herding,
        "crowd_implied_move_pct": r.crowd_implied_move_pct,
        "verdict": r.verdict,
        "verdict_margin": r.verdict_margin,
        "belief_balance": r.belief_balance,
        "pent_up_buy_usd": r.pent_up_buy_usd,
        "pent_up_sell_usd": r.pent_up_sell_usd,
        "mm_inventory_units": r.market_maker.inventory_units,
        "mm_cash_usd": r.market_maker.cash_usd,
        "mm_equity_usd": r.market_maker.equity_usd,
        "mm_fee_income_usd": r.market_maker.fee_income_usd,
        "trap_side": r.trap_side,
        "cost_usd": r.cost_usd,
        "forced_flows": None if r.forced_flows is None else [f.model_dump(mode="json") for f in r.forced_flows],
        "warnings": list(r.warnings),
        "payload": r.payload,
    }


# ── persona_days ────────────────────────────────────────────────────────────

def persona_day_orm_to_domain(row: PersonaDayORM) -> PersonaDayRecord:
    return PersonaDayRecord(
        id=row.id,
        run_id=row.run_id,
        population_id=row.population_id,
        persona_code=row.persona_code,
        symbol=row.symbol,
        simulation_date=row.simulation_date,
        archetype=row.archetype,
        model=row.model,
        state_before=WalletState(**_compat(row.state_before, _STATE_LEGACY)),
        input_hash=row.input_hash,
        decision=PersonaDecision(**row.decision),
        order=Order(**_compat(row.order_detail, _ORDER_LEGACY)),
        state_after=WalletState(**_compat(row.state_after, _STATE_LEGACY)),
        latency_s=row.latency_s,
        tokens_in=row.tokens_in,
        tokens_out=row.tokens_out,
        cost_usd=row.cost_usd,
        deposit_usd=row.deposit_usd or 0.0,
        n_tool_calls=row.n_tool_calls or 0,
        round=row.round,
    )


def persona_day_domain_to_orm_dict(d: PersonaDayRecord) -> dict:
    return {
        "id": d.id,
        "run_id": d.run_id,
        "population_id": d.population_id,
        "persona_code": d.persona_code,
        "symbol": d.symbol,
        "simulation_date": d.simulation_date,
        "archetype": d.archetype,
        "model": d.model,
        "action": d.order.side.value,
        "trigger": d.decision.trigger[:40],
        "is_fallback": d.decision.is_fallback,
        "order_source": d.decision.order_source,
        "deposit_usd": d.deposit_usd,
        "read": d.decision.read,
        "outlook_tomorrow": d.decision.outlook_tomorrow,
        "outlook_week": d.decision.outlook_week,
        "conviction": d.decision.conviction,
        "evidence": [e.model_dump(mode="json", exclude_none=True) for e in d.decision.evidence] or None,
        "grounding_ok": d.decision.grounding_ok,
        "n_tool_calls": d.n_tool_calls,
        "round": d.round,
        "order_usd": d.order.usd,
        "order_units": d.order.units,
        "cash_after": d.state_after.cash_usd,
        "units_after": d.state_after.units,
        "equity_after": d.state_after.equity_usd,
        "unrealized_pnl_pct_after": d.state_after.unrealized_pnl_pct,
        "input_hash": d.input_hash,
        "latency_s": d.latency_s,
        "tokens_in": d.tokens_in,
        "tokens_out": d.tokens_out,
        "cost_usd": d.cost_usd,
        "state_before": d.state_before.model_dump(mode="json"),
        "decision": d.decision.model_dump(mode="json"),
        "order_detail": d.order.model_dump(mode="json"),
        "state_after": d.state_after.model_dump(mode="json"),
    }


# ── crowd_run_audits ─────────────────────────────────────

def crowd_run_audit_orm_to_domain(row: CrowdRunAuditORM) -> CrowdRunAudit:
    return CrowdRunAudit(
        run_id=row.run_id,
        population_id=row.population_id,
        symbol=row.symbol,
        simulation_date=row.simulation_date,
        rule_version=row.rule_version,
        computed_at=row.computed_at,
        n_people=row.n_people,
        n_evaluated=row.n_evaluated,
        n_match=row.n_match,
        match_share=row.match_share,
        n_judgement=row.n_judgement,
        n_rule_trades=row.n_rule_trades,
        n_llm_trades=row.n_llm_trades,
        n_can_buy=row.n_can_buy,
        n_can_sell=row.n_can_sell,
        cash_share=row.cash_share,
        items=[PersonaRuleAudit.model_validate(item) for item in (row.details or [])],
    )


def crowd_run_audit_domain_to_orm_dict(a: CrowdRunAudit) -> dict:
    return {
        "run_id": a.run_id,
        "rule_version": a.rule_version,
        "population_id": a.population_id,
        "symbol": a.symbol,
        "simulation_date": a.simulation_date,
        "computed_at": a.computed_at,
        "n_people": a.n_people,
        "n_evaluated": a.n_evaluated,
        "n_match": a.n_match,
        "match_share": a.match_share,
        "n_judgement": a.n_judgement,
        "n_rule_trades": a.n_rule_trades,
        "n_llm_trades": a.n_llm_trades,
        "n_can_buy": a.n_can_buy,
        "n_can_sell": a.n_can_sell,
        "cash_share": a.cash_share,
        "details": [item.model_dump(mode="json") for item in a.items],
    }


# ── persona_tool_calls ───────────────────────────────────

def tool_call_orm_to_domain(row: PersonaToolCallORM) -> PersonaToolCall:
    return PersonaToolCall(
        id=row.id, run_id=row.run_id, population_id=row.population_id, persona_code=row.persona_code,
        symbol=row.symbol, simulation_date=row.simulation_date, called_at=row.called_at, tool=row.tool,
        arguments=dict(row.arguments or {}), result=row.result, ok=row.ok, n_results=row.n_results,
        n_dropped_after_close=row.n_dropped_after_close, cost_usd=row.cost_usd,
        provider=row.provider,
    )


def tool_call_domain_to_orm_dict(c: PersonaToolCall) -> dict:
    return {
        "id": c.id, "run_id": c.run_id, "population_id": c.population_id, "persona_code": c.persona_code,
        "symbol": c.symbol, "simulation_date": c.simulation_date, "called_at": c.called_at, "tool": c.tool,
        "arguments": c.arguments, "result": c.result, "ok": c.ok, "n_results": c.n_results,
        "n_dropped_after_close": c.n_dropped_after_close, "cost_usd": c.cost_usd,
        "provider": c.provider,
    }


# ── persona_messages ─────────────────────────────────────

def message_orm_to_domain(row: PersonaMessageORM) -> PersonaMessage:
    return PersonaMessage(
        id=row.id, run_id=row.run_id, population_id=row.population_id, symbol=row.symbol,
        simulation_date=row.simulation_date, round=row.round, sender=row.sender, kind=row.kind,
        recipient=row.recipient, text=row.text, reply_to=row.reply_to, grounded=row.grounded, created_at=row.created_at,
    )


def message_domain_to_orm_dict(m: PersonaMessage) -> dict:
    return {
        "id": m.id, "run_id": m.run_id, "population_id": m.population_id, "symbol": m.symbol,
        "simulation_date": m.simulation_date, "round": m.round, "sender": m.sender, "kind": m.kind,
        "recipient": m.recipient, "text": m.text, "reply_to": m.reply_to, "grounded": m.grounded, "created_at": m.created_at,
    }


# ── persona_relations ────────────────────────────────────

def relation_orm_to_domain(row: PersonaRelationORM) -> PersonaRelation:
    return PersonaRelation(
        id=row.id, run_id=row.run_id, population_id=row.population_id, symbol=row.symbol,
        simulation_date=row.simulation_date, persona_code=row.persona_code, other_code=row.other_code,
        kind=row.kind, reason=row.reason, created_at=row.created_at,
    )


def relation_domain_to_orm_dict(r: PersonaRelation) -> dict:
    return {
        "id": r.id, "run_id": r.run_id, "population_id": r.population_id, "symbol": r.symbol,
        "simulation_date": r.simulation_date, "persona_code": r.persona_code, "other_code": r.other_code,
        "kind": r.kind, "reason": r.reason, "created_at": r.created_at,
    }


# ── persona_stop_views ───────────────────────────────────

_STOP_VIEW_FIELDS = ("id", "run_id", "population_id", "persona_code", "symbol", "simulation_date", "archetype", "model",
                     "rule", "would_have_looked", "tool_calls", "input_hash", "latency_s", "tokens_in", "tokens_out",
                     "cost_usd", "created_at")


def stop_view_orm_to_domain(row: PersonaStopViewORM) -> PersonaStopView:
    return PersonaStopView(
        **{f: getattr(row, f) for f in _STOP_VIEW_FIELDS},
        wallet=WalletState.model_validate(row.wallet), decision=PersonaDecision.model_validate(row.decision),
    )


def stop_view_domain_to_orm_dict(v: PersonaStopView) -> dict:
    return {
        **{f: getattr(v, f) for f in _STOP_VIEW_FIELDS},
        "wallet": v.wallet.model_dump(mode="json"), "decision": v.decision.model_dump(mode="json"),
    }


# ── persona_wakes ────────────────────────────────────────

_WAKE_FIELDS = ("id", "population_id", "symbol", "simulation_date", "slot", "persona_code", "local_time", "doing",
                "looked", "mood", "action", "probabilities", "note", "expected", "post", "dms", "follow", "unfollow",
                "answered_by", "tokens_in", "tokens_out", "cost_usd", "created_at")


def wake_orm_to_domain(row: PersonaWakeORM) -> PersonaWake:
    return PersonaWake(**{f: getattr(row, f) for f in _WAKE_FIELDS})


def wake_domain_to_orm_dict(w: PersonaWake) -> dict:
    return {f: getattr(w, f) for f in _WAKE_FIELDS}


# ── person_memories ──────────────────────────────────────

def memory_orm_to_domain(row: PersonMemoryORM) -> PersonMemory:
    return PersonMemory(
        id=row.id, run_id=row.run_id, population_id=row.population_id, persona_code=row.persona_code,
        symbol=row.symbol, kind=row.kind, period_start=row.period_start, period_end=row.period_end,
        text=row.text, created_at=row.created_at,
    )


def memory_domain_to_orm_dict(m: PersonMemory) -> dict:
    return {
        "id": m.id, "run_id": m.run_id, "population_id": m.population_id, "persona_code": m.persona_code,
        "symbol": m.symbol, "kind": m.kind, "period_start": m.period_start, "period_end": m.period_end,
        "text": m.text, "created_at": m.created_at,
    }


# ── persona_beliefs ──────────────────────────────────────

def belief_orm_to_domain(row: PersonaBeliefORM) -> PersonaBelief:
    return PersonaBelief(
        id=row.id, run_id=row.run_id, population_id=row.population_id, persona_code=row.persona_code,
        symbol=row.symbol, simulation_date=row.simulation_date, text=row.text, from_fact=row.from_fact,
        note=row.note, created_at=row.created_at,
    )


def belief_domain_to_orm_dict(b: PersonaBelief) -> dict:
    return {
        "id": b.id, "run_id": b.run_id, "population_id": b.population_id, "persona_code": b.persona_code,
        "symbol": b.symbol, "simulation_date": b.simulation_date, "text": b.text, "from_fact": b.from_fact,
        "note": b.note, "created_at": b.created_at,
    }
