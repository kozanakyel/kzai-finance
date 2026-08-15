"""Enable Row Level Security on every public table.

Supabase shows tables as "Unrestricted" because tables created via Alembic
have RLS disabled by default. That matters on Supabase specifically: the
auto-generated PostgREST API is exposed with the project's anon key, and with
RLS off, anyone holding that key could read or write these tables over HTTP.

Enabling RLS with NO policies closes that door completely — the anon/API roles
match no policy and get nothing. The application itself is unaffected: it
connects through the pooler as the table owner (`postgres`), and owners bypass
RLS unless FORCE ROW LEVEL SECURITY is set (it is not).

Revision ID: 20260815_0008
Revises: 20260815_0007
Create Date: 2026-08-15 00:00:00
"""
from __future__ import annotations

from alembic import op


revision = "20260815_0008"
down_revision = "20260815_0007"
branch_labels = None
depends_on = None

TABLES = (
    "prices",
    "sentiments",
    "daily_newspapers",
    "simulation_runs",
    "vector_databases",
)


def upgrade() -> None:
    for table in TABLES:
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")


def downgrade() -> None:
    for table in TABLES:
        op.execute(f"ALTER TABLE {table} DISABLE ROW LEVEL SECURITY")
