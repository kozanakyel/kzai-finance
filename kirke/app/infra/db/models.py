"""Kirke's tables. Filing chain: subscriber -> request (a question) -> run -> evidence.

A run is one piece of work by the agents: a weekly issue, or the answer to a question the owner
chose. Prompts are not stored here: they are files in the repo, and each run keeps the
``prompt_version`` it was written with. Files (pages, PDFs, charts) live in R2, never here.
"""
from __future__ import annotations

from datetime import date, datetime
from typing import Any, Optional

from sqlalchemy import Boolean, Computed, Date, DateTime, Float, ForeignKey, Index, Integer, String, Text, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import ARRAY, JSONB, TSVECTOR
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.infra.db.base import Base


class Subscriber(Base):
    __tablename__ = "subscribers"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    code: Mapped[str] = mapped_column(String(16), unique=True)       # names the answer folder, never the email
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
    # itself. The owner closes it (`closed`) or has the agents answer it (`answering`, then `answered`
    # with a draft waiting, `sent` once the owner said send).
    # received | answering | answered | sent | closed
    status: Mapped[str] = mapped_column(String(24), index=True)
    queued_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    scheduled_for: Mapped[Optional[date]] = mapped_column(Date)
    guard: Mapped[Optional[dict[str, Any]]] = mapped_column(JSONB)                      # the guard's reading of the question
    ack_sent_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))    # "we have your question" mail
    digested_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))    # listed in the owner's daily mail

    subscriber: Mapped[Subscriber] = relationship(back_populates="requests")
    runs: Mapped[list["Run"]] = relationship(back_populates="request")


class Run(Base):
    """One piece of work by the agents, from the first decision to the stored draft."""

    __tablename__ = "runs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    kind: Mapped[str] = mapped_column(String(16), index=True)          # weekly | answer | daily (the night mail) | chat
    request_id: Mapped[Optional[int]] = mapped_column(ForeignKey("requests.id", ondelete="SET NULL"), index=True)
    # running | draft | published | sent | failed | discarded; a night mail is sent | missing (the "no result" mail)
    status: Mapped[str] = mapped_column(String(24), index=True)
    tier: Mapped[Optional[str]] = mapped_column(String(24))            # short_answer ... weekly_issue
    title: Mapped[Optional[str]] = mapped_column(Text)
    window_start: Mapped[Optional[date]] = mapped_column(Date)
    window_end: Mapped[Optional[date]] = mapped_column(Date)
    issue_number: Mapped[Optional[int]] = mapped_column(Integer, unique=True)   # weekly issues, once published
    secret: Mapped[str] = mapped_column(String(40), unique=True)       # names the draft's unlisted address
    draft_key: Mapped[Optional[str]] = mapped_column(Text)             # R2 prefix of the draft
    public_key: Mapped[Optional[str]] = mapped_column(Text)            # R2 prefix once published or sent
    output: Mapped[Optional[dict[str, Any]]] = mapped_column(JSONB)    # the lead's Publication, as written
    cost: Mapped[Optional[dict[str, Any]]] = mapped_column(JSONB)
    trace_id: Mapped[Optional[str]] = mapped_column(String(64))
    prompt_version: Mapped[str] = mapped_column(String(32))
    error: Mapped[Optional[str]] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    finished_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    published_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))

    request: Mapped[Optional[Request]] = relationship(back_populates="runs")
    evidence: Mapped[list["Evidence"]] = relationship(back_populates="run")


class Evidence(Base):
    """Every datum a run used: source, url, when it was fetched, what came back."""

    __tablename__ = "evidence"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)      # cited in the text as E<id>
    run_id: Mapped[int] = mapped_column(ForeignKey("runs.id", ondelete="CASCADE"), index=True)
    kind: Mapped[str] = mapped_column(String(80), default="")       # the source function, e.g. flows.etf_flows
    source: Mapped[str] = mapped_column(String(160))
    url: Mapped[Optional[str]] = mapped_column(Text)
    retrieved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    payload: Mapped[Any] = mapped_column(JSONB)

    run: Mapped[Run] = relationship(back_populates="evidence")


class SourceCache(Base):
    """Public market data, kept for a while so runs on the same day do not fetch it again."""

    __tablename__ = "source_cache"

    key: Mapped[str] = mapped_column(String(400), primary_key=True)
    payload: Mapped[Any] = mapped_column(JSONB)                     # the Datum: kind, source, url, data
    fetched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)


class KzaiDay(Base):
    """A local copy of one KZAI day, as the API returned it. The crowd arithmetic runs here."""

    __tablename__ = "kzai_days"

    day: Mapped[date] = mapped_column(Date, primary_key=True)
    payload: Mapped[dict[str, Any]] = mapped_column(JSONB)
    fetched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class StudioMember(Base):
    """Who may use Kirke Studio: the owner, and guests the owner approved from the waitlist.

    A visitor asks on kirkeai.org/studio (``pending``); the owner approves (``active``, with a one-time trial
    budget in dollars) or rejects; an active guest can be revoked. The owner's row is made from
    STUDIO_OWNER_EMAIL on first use and has no budget of its own here (the monthly Studio budget applies)."""

    __tablename__ = "studio_members"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    email: Mapped[str] = mapped_column(String(320), unique=True)               # lower case
    name: Mapped[Optional[str]] = mapped_column(String(120))
    role: Mapped[str] = mapped_column(String(16), default="guest")             # owner | guest
    status: Mapped[str] = mapped_column(String(16), default="pending", index=True)  # pending | active | rejected | revoked
    budget_usd: Mapped[Optional[float]] = mapped_column(Float)                 # a guest's trial, in total (not monthly)
    note: Mapped[Optional[str]] = mapped_column(Text)                          # what they wrote when they asked
    source: Mapped[str] = mapped_column(String(16), default="waitlist")        # waitlist | owner
    requested_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    decided_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    owner_mailed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))     # "new request" mail to the owner
    acked_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))            # "we have your request" mail
    welcomed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))         # "you are in" mail
    exhausted_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))        # the trial ran out (owner mailed)
    access_synced_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))    # Cloudflare Access list up to date


class Conversation(Base):
    """One chat between a Studio member (or the owner's CLI) and a Kirke agent. Its run row carries the evidence and the bill."""

    __tablename__ = "conversations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    member_id: Mapped[Optional[int]] = mapped_column(ForeignKey("studio_members.id", ondelete="SET NULL"), index=True)
    agent: Mapped[str] = mapped_column(String(40), default="chat")
    title: Mapped[Optional[str]] = mapped_column(Text)
    run_id: Mapped[Optional[int]] = mapped_column(ForeignKey("runs.id", ondelete="SET NULL"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class ConversationMessage(Base):
    """The messages of one turn, as Pydantic AI wrote them (ModelMessagesTypeAdapter JSON)."""

    __tablename__ = "conversation_messages"
    __table_args__ = (UniqueConstraint("conversation_id", "seq", name="uq_conversation_messages_seq"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    conversation_id: Mapped[int] = mapped_column(ForeignKey("conversations.id", ondelete="CASCADE"))
    seq: Mapped[int] = mapped_column(Integer)
    messages: Mapped[list[Any]] = mapped_column(JSONB)
    cost: Mapped[Optional[dict[str, Any]]] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Memory(Base):
    """A short fact the owner asked Kirke to keep across chats. Forgetting keeps the row, dated."""

    __tablename__ = "memories"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    text: Mapped[str] = mapped_column(Text)
    conversation_id: Mapped[Optional[int]] = mapped_column(ForeignKey("conversations.id", ondelete="SET NULL"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    forgotten_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))


class MemoryItem(Base):
    """What Kirke Studio keeps across chats: a fact, a preference, a decision, a finding or a hypothesis.

    ``tsv`` is a generated column for Postgres full-text search ('simple' config, so Turkish and English
    both match); forgetting keeps the row, dated. Pinned rows always go into the memory index."""

    __tablename__ = "memory_items"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    kind: Mapped[str] = mapped_column(String(20), default="fact")
    text: Mapped[str] = mapped_column(Text)
    tags: Mapped[list[str]] = mapped_column(ARRAY(String(40)), default=list)
    evidence: Mapped[Optional[str]] = mapped_column(Text)          # where it came from: an evidence id, a URL, "owner"
    member_id: Mapped[Optional[int]] = mapped_column(ForeignKey("studio_members.id", ondelete="CASCADE"), index=True)
    pinned: Mapped[bool] = mapped_column(Boolean, default=False)
    conversation_id: Mapped[Optional[int]] = mapped_column(ForeignKey("conversations.id", ondelete="SET NULL"))
    tsv: Mapped[Any] = mapped_column(TSVECTOR, Computed("to_tsvector('simple'::regconfig, text)", persisted=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    forgotten_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))


class ConversationSummary(Base):
    """A conversation's turns 1..upto_seq, summarised, so a long chat sends the summary and the last turns."""

    __tablename__ = "conversation_summaries"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    conversation_id: Mapped[int] = mapped_column(ForeignKey("conversations.id", ondelete="CASCADE"))
    upto_seq: Mapped[int] = mapped_column(Integer)
    text: Mapped[str] = mapped_column(Text)
    cost: Mapped[Optional[dict[str, Any]]] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


Index("ix_requests_schedule", Request.status, Request.scheduled_for, Request.queued_at)
Index("ix_runs_kind_window", Run.kind, Run.window_end)


class LlmCounter(Base):
    """A count per UTC day, e.g. requests to OpenRouter's free models (one shared limit for the account)."""

    __tablename__ = "llm_counters"

    day: Mapped[date] = mapped_column(Date, primary_key=True)
    key: Mapped[str] = mapped_column(String(60), primary_key=True)
    count: Mapped[int] = mapped_column(Integer, default=0)


class ResearchSource(Base):
    """A page, paper or API result the research agent read. The full text stays here, never in the model's
    context: the agent greps it, searches it, or has the extractor pull the passages a question needs."""

    __tablename__ = "research_sources"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    url: Mapped[Optional[str]] = mapped_column(Text)
    title: Mapped[Optional[str]] = mapped_column(Text)
    kind: Mapped[str] = mapped_column(String(20), default="web")       # web, api, search
    text: Mapped[str] = mapped_column(Text)
    chars: Mapped[int] = mapped_column(Integer, default=0)
    conversation_id: Mapped[Optional[int]] = mapped_column(Integer)
    member_id: Mapped[Optional[int]] = mapped_column(ForeignKey("studio_members.id", ondelete="CASCADE"), index=True)
    tsv: Mapped[Any] = mapped_column(TSVECTOR, Computed("to_tsvector('simple'::regconfig, coalesce(title, '') || ' ' || text)", persisted=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class ResearchNote(Base):
    """The research agent's memory: what it found for a question, with the sources it rests on. Recalled by
    full-text search; recalls are counted so the owner can see what the memory is worth."""

    __tablename__ = "research_notes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    question: Mapped[str] = mapped_column(Text)
    text: Mapped[str] = mapped_column(Text)
    source_ids: Mapped[list[int]] = mapped_column(ARRAY(Integer), default=list)
    tags: Mapped[list[str]] = mapped_column(ARRAY(String(40)), default=list)
    recalls: Mapped[int] = mapped_column(Integer, default=0)
    last_recalled_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    member_id: Mapped[Optional[int]] = mapped_column(ForeignKey("studio_members.id", ondelete="CASCADE"), index=True)
    tsv: Mapped[Any] = mapped_column(TSVECTOR, Computed("to_tsvector('simple'::regconfig, question || ' ' || text)", persisted=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
