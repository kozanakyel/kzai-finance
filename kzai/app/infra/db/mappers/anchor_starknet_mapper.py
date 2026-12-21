"""Domain <-> ORM mapping for AnchorStarknet / AnchorStarknetORM."""
from __future__ import annotations

from app.anchors.models import AnchorStarknet
from app.infra.db.models import AnchorStarknetORM


def orm_to_domain(row: AnchorStarknetORM) -> AnchorStarknet:
    return AnchorStarknet(
        symbol=row.symbol,
        population_id=row.population_id,
        day=row.day,
        chain_root=row.chain_root,  # pragma: allowlist secret
        network=row.network,
        contract_address=row.contract_address,
        tx_hash=row.tx_hash,
        status=row.status,
        error=row.error,
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


def domain_to_orm_dict(row: AnchorStarknet) -> dict:
    return row.model_dump()
