"""The report desk's six tables.

Revision ID: 0001
Revises:
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "subscribers",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("code", sa.String(16), nullable=False, unique=True),
        sa.Column("email", sa.String(320), nullable=False, unique=True),
        sa.Column("role", sa.String(16), nullable=False, server_default="reader"),
        sa.Column("lang", sa.String(8), nullable=False, server_default="en"),
        sa.Column("confirmed_at", sa.DateTime(timezone=True)),
        sa.Column("weekly_opt_in", sa.Boolean, nullable=False, server_default=sa.false()),
        sa.Column("unsub_token", sa.String(64), nullable=False, unique=True),
    )
    op.create_table(
        "requests",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("subscriber_id", sa.Integer, sa.ForeignKey("subscribers.id", ondelete="CASCADE"), nullable=False),
        sa.Column("question", sa.Text, nullable=False),
        sa.Column("lang", sa.String(8), nullable=False),
        sa.Column("status", sa.String(24), nullable=False),
        sa.Column("queued_at", sa.DateTime(timezone=True)),
        sa.Column("scheduled_for", sa.Date),
    )
    op.create_index("ix_requests_subscriber_id", "requests", ["subscriber_id"])
    op.create_index("ix_requests_status", "requests", ["status"])
    op.create_index("ix_requests_schedule", "requests", ["status", "scheduled_for", "queued_at"])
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
    op.create_index("ix_reports_request_id", "reports", ["request_id"])
    op.create_index("ix_reports_status", "reports", ["status"])
    op.create_table(
        "evidence",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("report_id", sa.Integer, sa.ForeignKey("reports.id", ondelete="CASCADE"), nullable=False),
        sa.Column("source", sa.String(160), nullable=False),
        sa.Column("url", sa.Text),
        sa.Column("retrieved_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("payload", postgresql.JSONB, nullable=False),
    )
    op.create_index("ix_evidence_report_id", "evidence", ["report_id"])
    op.create_table(
        "claims",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("report_id", sa.Integer, sa.ForeignKey("reports.id", ondelete="CASCADE"), nullable=False),
        sa.Column("text", sa.Text, nullable=False),
        sa.Column("due_at", sa.Date, nullable=False),
        sa.Column("outcome", sa.Text),
    )
    op.create_index("ix_claims_report_id", "claims", ["report_id"])
    op.create_index("ix_claims_due_at", "claims", ["due_at"])
    op.create_table(
        "kzai_days",
        sa.Column("day", sa.Date, primary_key=True),
        sa.Column("payload", postgresql.JSONB, nullable=False),
        sa.Column("fetched_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )


def downgrade() -> None:
    for table in ("kzai_days", "claims", "evidence", "reports", "requests", "subscribers"):
        op.drop_table(table)
