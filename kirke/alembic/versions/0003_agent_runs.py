"""Agent runs replace the fixed three-page reports: runs, evidence by run, and the source cache.

The reports, claims and evidence tables of the old pipeline held no rows on the server when this
was written (checked 2026-11-15), so they are dropped rather than carried over.

Revision ID: 0003
Revises: 0002
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.drop_table("claims")
    op.drop_table("evidence")
    op.drop_table("reports")

    op.create_table(
        "runs",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("kind", sa.String(16), nullable=False),
        sa.Column("request_id", sa.Integer, sa.ForeignKey("requests.id", ondelete="SET NULL")),
        sa.Column("status", sa.String(24), nullable=False),
        sa.Column("tier", sa.String(24)),
        sa.Column("title", sa.Text),
        sa.Column("window_start", sa.Date),
        sa.Column("window_end", sa.Date),
        sa.Column("issue_number", sa.Integer, unique=True),
        sa.Column("secret", sa.String(40), nullable=False, unique=True),
        sa.Column("draft_key", sa.Text),
        sa.Column("public_key", sa.Text),
        sa.Column("output", postgresql.JSONB),
        sa.Column("cost", postgresql.JSONB),
        sa.Column("trace_id", sa.String(64)),
        sa.Column("prompt_version", sa.String(32), nullable=False),
        sa.Column("error", sa.Text),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("finished_at", sa.DateTime(timezone=True)),
        sa.Column("published_at", sa.DateTime(timezone=True)),
    )
    op.create_index("ix_runs_kind", "runs", ["kind"])
    op.create_index("ix_runs_status", "runs", ["status"])
    op.create_index("ix_runs_request_id", "runs", ["request_id"])
    op.create_index("ix_runs_kind_window", "runs", ["kind", "window_end"])

    op.create_table(
        "evidence",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("run_id", sa.Integer, sa.ForeignKey("runs.id", ondelete="CASCADE"), nullable=False),
        sa.Column("kind", sa.String(80), nullable=False, server_default=""),
        sa.Column("source", sa.String(160), nullable=False),
        sa.Column("url", sa.Text),
        sa.Column("retrieved_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("payload", postgresql.JSONB),
    )
    op.create_index("ix_evidence_run_id", "evidence", ["run_id"])

    op.create_table(
        "source_cache",
        sa.Column("key", sa.String(400), primary_key=True),
        sa.Column("payload", postgresql.JSONB),
        sa.Column("fetched_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_source_cache_expires_at", "source_cache", ["expires_at"])


def downgrade() -> None:
    op.drop_table("source_cache")
    op.drop_table("evidence")
    op.drop_table("runs")
    op.create_table(
        "reports",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("request_id", sa.Integer, sa.ForeignKey("requests.id", ondelete="CASCADE"), nullable=False),
        sa.Column("plan", postgresql.JSONB),
        sa.Column("draft", postgresql.JSONB),
        sa.Column("status", sa.String(24), nullable=False),
        sa.Column("prompt_version", sa.String(32), nullable=False),
        sa.Column("html_path", sa.Text),
        sa.Column("pdf_path", sa.Text),
        sa.Column("trace_id", sa.String(64)),
    )
    op.create_table(
        "evidence",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("report_id", sa.Integer, sa.ForeignKey("reports.id", ondelete="CASCADE"), nullable=False),
        sa.Column("source", sa.String(160), nullable=False),
        sa.Column("url", sa.Text),
        sa.Column("retrieved_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("payload", postgresql.JSONB),
    )
    op.create_table(
        "claims",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("report_id", sa.Integer, sa.ForeignKey("reports.id", ondelete="CASCADE"), nullable=False),
        sa.Column("text", sa.Text, nullable=False),
        sa.Column("due_at", sa.Date, nullable=False),
        sa.Column("outcome", sa.Text),
    )
