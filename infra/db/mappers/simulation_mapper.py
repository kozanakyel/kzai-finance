"""Domain ↔ ORM mapping for SimulationRunRecord / SimulationORM."""
from __future__ import annotations

from core.domain.simulation_record import SimulationRunRecord
from infra.db.models import SimulationORM


def orm_to_domain(row: SimulationORM) -> SimulationRunRecord:
    return SimulationRunRecord(
        run_id=row.run_id,
        symbol=row.symbol,
        simulation_date=row.simulation_date,
        generated_at=row.generated_at,
        engine_version=row.engine_version,
        final_short_term_bias=row.final_short_term_bias,
        final_medium_term_bias=row.final_medium_term_bias,
        final_confidence=row.final_confidence,
        total_buy_pressure=row.total_buy_pressure,
        total_sell_pressure=row.total_sell_pressure,
        total_hold_percentage=row.total_hold_percentage,
        weighted_capital_flow=row.weighted_capital_flow,
        dominant_emotion=row.dominant_emotion,
        net_market_bias=row.net_market_bias,
        herding_intensity=row.herding_intensity,
        herding_direction=row.herding_direction,
        capital_weighted_herding=row.capital_weighted_herding,
        ml_prediction=row.ml_prediction,
        ml_confidence=row.ml_confidence,
        latest_price=row.latest_price,
        payload=row.payload or {},
    )


def domain_to_orm_dict(record: SimulationRunRecord) -> dict:
    """Flatten for insert. The symbol lives on the record, unlike the other mappers."""
    return {
        "run_id": record.run_id,
        "symbol": record.symbol,
        "simulation_date": record.simulation_date,
        "generated_at": record.generated_at,
        "engine_version": record.engine_version,
        "final_short_term_bias": record.final_short_term_bias,
        "final_medium_term_bias": record.final_medium_term_bias,
        "final_confidence": record.final_confidence,
        "total_buy_pressure": record.total_buy_pressure,
        "total_sell_pressure": record.total_sell_pressure,
        "total_hold_percentage": record.total_hold_percentage,
        "weighted_capital_flow": record.weighted_capital_flow,
        "dominant_emotion": record.dominant_emotion,
        "net_market_bias": record.net_market_bias,
        "herding_intensity": record.herding_intensity,
        "herding_direction": record.herding_direction,
        "capital_weighted_herding": record.capital_weighted_herding,
        "ml_prediction": record.ml_prediction,
        "ml_confidence": record.ml_confidence,
        "latest_price": record.latest_price,
        "payload": record.payload,
    }
