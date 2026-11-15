"""Kirke's six tables. Filing chain: subscriber -> request -> report -> evidence, claims.

Prompts are not stored here: they are files in the repo, and each report row keeps the
``prompt_version`` it was written with.
"""
from __future__ import annotations

from datetime import date, datetime
from typing import Any, Optional

from sqlalchemy import Boolean, Date, DateTime, ForeignKey, Index, Integer, String, Text, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from desk.infra.db.base import Base


class Subscriber(Base):
    __tablename__ = "subscribers"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    code: Mapped[str] = mapped_column(String(16), unique=True)       # names the storage folder, never the email
    email: Mapped[str] = mapped_column(String(320), unique=True)
    role: Mapped[str] = mapped_column(String(16), default="reader")  # owner | reader
    lang: Mapped[str] = mapped_column(String(8), default="en")
    confirmed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    weekly_opt_in: Mapped[bool] = mapped_column(Boolean, default=False)
    unsub_token: Mapped[str] = mapped_column(String(64), unique=True)

    requests: Mapped[list["Request"]] = relationship(back_populates="subscriber")


class Request(Base):
    __tablename__ = "requests"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    subscriber_id: Mapped[int] = mapped_column(ForeignKey("subscribers.id", ondelete="CASCADE"), index=True)
    question: Mapped[str] = mapped_column(Text)
    lang: Mapped[str] = mapped_column(String(8))
    # A question left on the site is `received` and waits for a person: nothing is written for it by
    # itself. The owner closes it (`closed`) or files it for a report (`queued`).
    # received | closed | pending_confirm | queued | running | done | rejected | failed
    status: Mapped[str] = mapped_column(String(24), index=True)
    queued_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    scheduled_for: Mapped[Optional[date]] = mapped_column(Date)
    guard: Mapped[Optional[dict[str, Any]]] = mapped_column(JSONB)                      # the guard's reading of the question
    ack_sent_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))    # "we have your question" mail
    digested_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))    # listed in the owner's daily mail

    subscriber: Mapped[Subscriber] = relationship(back_populates="requests")
    reports: Mapped[list["Report"]] = relationship(back_populates="request")


class Report(Base):
    __tablename__ = "reports"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)      # the report number printed on the page
    request_id: Mapped[int] = mapped_column(ForeignKey("requests.id", ondelete="CASCADE"), index=True)
    plan: Mapped[Optional[dict[str, Any]]] = mapped_column(JSONB)   # classification and the agent's ReportPlan
    draft: Mapped[Optional[dict[str, Any]]] = mapped_column(JSONB)  # everything needed to render the report again
    # writing | awaiting_approval | approved | sent | rejected | failed
    status: Mapped[str] = mapped_column(String(24), index=True)
    prompt_version: Mapped[str] = mapped_column(String(32))
    html_path: Mapped[Optional[str]] = mapped_column(Text)
    pdf_path: Mapped[Optional[str]] = mapped_column(Text)
    trace_id: Mapped[Optional[str]] = mapped_column(String(64))

    request: Mapped[Request] = relationship(back_populates="reports")
    evidence: Mapped[list["Evidence"]] = relationship(back_populates="report")
    claims: Mapped[list["Claim"]] = relationship(back_populates="report")


class Evidence(Base):
    __tablename__ = "evidence"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)      # cited in a draft as E<id>
    report_id: Mapped[int] = mapped_column(ForeignKey("reports.id", ondelete="CASCADE"), index=True)
    source: Mapped[str] = mapped_column(String(160))
    url: Mapped[Optional[str]] = mapped_column(Text)
    retrieved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    payload: Mapped[Any] = mapped_column(JSONB)

    report: Mapped[Report] = relationship(back_populates="evidence")


class Claim(Base):
    __tablename__ = "claims"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    report_id: Mapped[int] = mapped_column(ForeignKey("reports.id", ondelete="CASCADE"), index=True)
    text: Mapped[str] = mapped_column(Text)
    due_at: Mapped[date] = mapped_column(Date, index=True)
    outcome: Mapped[Optional[str]] = mapped_column(Text)            # empty until someone scores it

    report: Mapped[Report] = relationship(back_populates="claims")


class KzaiDay(Base):
    """A local copy of one KZAI day, as the API returned it. The similar-day query runs here."""

    __tablename__ = "kzai_days"

    day: Mapped[date] = mapped_column(Date, primary_key=True)
    payload: Mapped[dict[str, Any]] = mapped_column(JSONB)
    fetched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


Index("ix_requests_schedule", Request.status, Request.scheduled_for, Request.queued_at)
