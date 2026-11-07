"""Asset-neutral columns and population ids (the two-layer split, 2026-11-07).

Column renames (history keeps its rows, only the names change):

* ``sentiments.bitcoin_sentiment``    -> ``asset_sentiment``
* ``personas.initial_btc_fraction``   -> ``initial_asset_fraction``
* ``crowd_runs.mm_inventory_btc``     -> ``mm_inventory_units``
* ``persona_days.order_btc``          -> ``order_units``
* ``persona_days.btc_after``          -> ``units_after``

``personas.symbol`` is dropped: a population is a roster of people, the symbol is the
run's. The primary key ``(population_id, persona_code)`` is untouched.

Population ids ``btc-v1`` / ``btc-v2`` become ``crowd-v1`` / ``crowd-v2`` in every table
that stores one (``personas``, ``crowd_runs``, ``persona_days``, ``crowd_run_audits``,
``persona_tool_calls``, ``persona_messages``, ``persona_beliefs``) and in
``personas.home_path`` (``btc-v2/CAUT-04`` -> ``crowd-v2/CAUT-04``). The seeded draws keep
their old namespace in code (``core/society/seeds.py``), so nothing minted or drawn moves.

``personas.traits`` is the one JSON rewritten, because ``personas`` is an upsert table, not a
log: ``reflexes.rebalance.target_btc_weight`` becomes ``target_asset_weight``.

``persona_messages.text`` and ``persona_beliefs.text`` widen from 280 characters to text:
nothing a person says is cut any more.

Keys inside stored JSON (``state_before.btc_units``, ``order_detail.btc``, payload blocks)
are **not** rewritten: ``infra/db/mappers/crowd_mapper.py`` reads the old keys.
``simulation_runs`` is untouched.

Revision ID: 20261107_0018
Revises: 20261018_0017
Create Date: 2026-11-07 20:00:00
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op


revision = "20261107_0018"
down_revision = "20261018_0017"
branch_labels = None
depends_on = None

POPULATION_TABLES = (
    "personas", "crowd_runs", "persona_days", "crowd_run_audits",
    "persona_tool_calls", "persona_messages", "persona_beliefs",
)
POPULATION_IDS = (("btc-v1", "crowd-v1"), ("btc-v2", "crowd-v2"))


def _rewrite_population_ids(pairs) -> None:
    # Literal SQL on purpose: the ids are constants above, and the offline renderer
    # (scripts/alembic_via_https.py, HTTPS-only cloud sessions) carries no bind params.
    for old, new in pairs:
        for table in POPULATION_TABLES:
            op.execute(f"UPDATE {table} SET population_id = '{new}' WHERE population_id = '{old}'")
        op.execute(
            f"UPDATE personas SET home_path = '{new}' || substr(home_path, {len(old) + 1}) "
            f"WHERE home_path LIKE '{old}/%'"
        )


def _rename_band_key(old: str, new: str) -> None:
    op.execute(
        f"UPDATE personas SET traits = jsonb_set(traits #- '{{reflexes,rebalance,{old}}}', "
        f"'{{reflexes,rebalance,{new}}}', traits #> '{{reflexes,rebalance,{old}}}') "
        f"WHERE traits #> '{{reflexes,rebalance,{old}}}' IS NOT NULL"
    )


def upgrade() -> None:
    op.alter_column("sentiments", "bitcoin_sentiment", new_column_name="asset_sentiment")
    op.alter_column("personas", "initial_btc_fraction", new_column_name="initial_asset_fraction")
    op.alter_column("crowd_runs", "mm_inventory_btc", new_column_name="mm_inventory_units")
    op.alter_column("persona_days", "order_btc", new_column_name="order_units")
    op.alter_column("persona_days", "btc_after", new_column_name="units_after")

    op.drop_index("ix_personas_symbol", table_name="personas")
    op.drop_column("personas", "symbol")

    op.alter_column("persona_messages", "text", type_=sa.Text(), existing_type=sa.String(280), existing_nullable=False)
    op.alter_column("persona_beliefs", "text", type_=sa.Text(), existing_type=sa.String(280), existing_nullable=False)

    _rename_band_key("target_btc_weight", "target_asset_weight")
    _rewrite_population_ids(POPULATION_IDS)


def downgrade() -> None:
    _rewrite_population_ids([(new, old) for old, new in POPULATION_IDS])
    _rename_band_key("target_asset_weight", "target_btc_weight")

    # a longer text would not fit the old column: keep the first 280 characters
    op.execute(sa.text("UPDATE persona_messages SET text = left(text, 280) WHERE length(text) > 280"))
    op.execute(sa.text("UPDATE persona_beliefs SET text = left(text, 280) WHERE length(text) > 280"))
    op.alter_column("persona_messages", "text", type_=sa.String(280), existing_type=sa.Text(), existing_nullable=False)
    op.alter_column("persona_beliefs", "text", type_=sa.String(280), existing_type=sa.Text(), existing_nullable=False)

    # every stored population traded BTCUSDT; the column comes back filled with it
    op.add_column("personas", sa.Column("symbol", sa.String(20), nullable=False, server_default="BTCUSDT"))
    op.alter_column("personas", "symbol", server_default=None)
    op.create_index("ix_personas_symbol", "personas", ["symbol"])

    op.alter_column("persona_days", "units_after", new_column_name="btc_after")
    op.alter_column("persona_days", "order_units", new_column_name="order_btc")
    op.alter_column("crowd_runs", "mm_inventory_units", new_column_name="mm_inventory_btc")
    op.alter_column("personas", "initial_asset_fraction", new_column_name="initial_btc_fraction")
    op.alter_column("sentiments", "asset_sentiment", new_column_name="bitcoin_sentiment")
