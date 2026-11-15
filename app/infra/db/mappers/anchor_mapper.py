"""Domain <-> ORM mapping for Anchor / AnchorORM."""
from __future__ import annotations

from app.anchors.models import Anchor
from app.infra.db.models import AnchorORM


def orm_to_domain(row: AnchorORM) -> Anchor:
    return Anchor(
        symbol=row.symbol, population_id=row.population_id, day=row.day, public_hash=row.public_hash,
        full_hash=row.full_hash, prev_root=row.prev_root, root=row.root, manifest=dict(row.manifest),
        created_at=row.created_at,
        ots_proof=row.ots_proof, ots_status=row.ots_status, ots_upgraded_at=row.ots_upgraded_at,
        bitcoin_height=row.bitcoin_height, note=row.note,
    )


def domain_to_orm_dict(anchor: Anchor) -> dict:
    return anchor.model_dump()
