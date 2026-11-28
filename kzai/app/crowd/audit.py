"""The rule check on a run: how much of it a fixed rule table reproduces, and who could trade.

``audit_day`` runs on every stored day; ``rebuild_payloads`` rebuilds what people saw
from stored rows, for runs stored before the audit existed. No model, no I/O.
"""
from __future__ import annotations

from app.crowd.checklist_audit import CURRENT_RULE_VERSION, audit_decision, audit_run
from app.crowd.config import ARCHETYPE_LIMITS
from app.crowd.inputs import build_persona_payload, social_for
from app.crowd.models import CrowdRunAudit, CrowdRunRecord
from app.finance.ledger import order_capacity, personal_limits
from app.market.assets import get_asset
from app.market.market_day import MARKET_KEYS, SENTIMENT_KEYS, in_order
from app.people.models import Persona, PersonaDayRecord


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
        spec = personal_limits(ARCHETYPE_LIMITS[persona.archetype], persona.traits)
        can_buy, can_sell = order_capacity(d.state_before, spec, record.close)
        cash += d.state_before.cash_usd
        equity += d.state_before.cash_usd + d.state_before.units * record.close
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
    rebuild is byte-identical (traits added later change it)."""
    by_code = {p.persona_code: p for p in personas}
    unit_name = get_asset(record.symbol).unit_name
    market = in_order(record.payload.get("market") or {}, MARKET_KEYS)
    sentiment = in_order(record.payload.get("sentiment") or {}, SENTIMENT_KEYS)
    return {
        d.persona_code: build_persona_payload(
            by_code[d.persona_code], d.state_before, market, sentiment, digest,
            social_for(by_code[d.persona_code], yesterday, by_code, unit_name),
        )
        for d in day_records
    }
