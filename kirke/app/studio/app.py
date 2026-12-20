"""Kirke Studio: a web chat with Kirke for the owner and the guests the owner let in. Its own container
(kirke-studio), behind Cloudflare Access. Every route below except health is for a signed-in member, and
each member sees only their own chats, memory, evidence and files (the owner also sees weekly runs' evidence).

    uvicorn app.studio.app:app --host 0.0.0.0 --port 8200        (main.py studio)

    GET    /api/health                       liveness (no login)
    GET    /api/status                       who is signed in, their budget (owner: month, guest: trial), cost per chat
    GET    /api/conversations                the latest chats
    POST   /api/conversations                a new chat -> {id}
    GET    /api/conversations/{id}/messages  every turn, as UI messages (text, tool calls and their cards)
    GET    /api/conversations/{id}/turns     each turn's cost, model mode and the agents' totals
    PATCH  /api/conversations/{id}           rename a chat
    DELETE /api/conversations/{id}           wipe a chat's words, keep its cost
    GET    /api/evidence/{id}                one evidence row (source, url, time, data)
    POST   /api/chat/{id}                    one turn: the member's message in, Kirke's answer and the agents' activity streamed (SSE);
                                             402 when a guest's trial is used up; a message outside Kirke's scope
                                             gets a fixed answer, with no Kirke run (scope.py)
    GET    /api/memory                       what is kept;  POST adds, PATCH edits, DELETE forgets
    GET    /api/files/{key}                  a chart or file a Studio turn stored (R2), behind the login
    GET    /api/members                      owner only: everyone who asked or was let in, with their spend
    POST   /api/members                      owner only: let someone in directly (an active guest)
    POST   /api/members/{id}/{action}        owner only: approve, reject, revoke (Access list + welcome mail follow)
    PATCH  /api/members/{id}                 owner only: a guest's trial budget
    GET    /*                                the web app (studio/dist), if it was built

The stream is plain Server-Sent Events from this app, in the AI SDK's data-stream format, which
Pydantic AI writes itself (pydantic_ai.ui.vercel_ai); the browser reads it with a small reader of our
own (studio/src/stream.ts), no client library. History stays on the server
(``manage_message_history='server'``): the browser sends only the new message.

Unlike kirke-api, this app holds model keys, so it is never reachable without a member's login.
"""
from __future__ import annotations

import asyncio
import mimetypes
import re
from contextlib import asynccontextmanager
from dataclasses import replace
from typing import Any, AsyncIterator

from fastapi import Depends, FastAPI, HTTPException, Request, status
from fastapi.responses import FileResponse, JSONResponse, Response
from pydantic import BaseModel, Field, ValidationError
from pydantic_ai import Agent
from pydantic_ai.messages import ModelRequest, ModelResponse, TextPart, UserPromptPart
from pydantic_ai.models.function import FunctionModel
from pydantic_ai.ui.vercel_ai import VercelAIAdapter
from pydantic_ai.ui.vercel_ai.response_types import DataChunk, ErrorChunk

from app.agents.registry import build_agent, usage_limits
from app.config.settings import REPO_ROOT, settings
from app.conversation import store
from app.infra.db import session as db
from sqlalchemy import select

from app.infra.db.models import ConversationMessage, Run
from app.infra.storage.base import report_storage
from app.infra.tracing import current_trace_id, flush, instrument_agents, trace, trace_attributes
from app.runtime.state import current_run
from app.shared.errors import QueueRuleError
from app.studio import budget as budget_mod
from app.studio.activity import Feed, current_feed
from app.studio import history as history_mod
from app.studio import memory as memory_store
from app.studio import invites
from app.studio import members as members_mod
from app.studio import scope
from app.studio.auth import require_member, require_owner
from app.studio.members import Member
from app.studio.turn import AGENT, finish, new_conversation, prepare

DIST = REPO_ROOT / "studio" / "dist"
FILE_KEY = re.compile(r"runs/(\d+)/(charts/c\d+\.(?:svg|png)|studio/\d+/f[\d.]+-[A-Za-z0-9_\-]+\.(?:csv|md|json|txt))")

_store: dict[str, Any] = {"files": None}


def files():
    """The bucket; tests swap in a memory store."""
    if _store["files"] is None:
        _store["files"] = report_storage()
    return _store["files"]


@asynccontextmanager
async def lifespan(app: FastAPI):
    yield
    await db.dispose()


app = FastAPI(title="Kirke Studio", lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
me = Depends(require_member)           # the owner or an active guest: each sees only their own chats and memory
owner = Depends(require_owner)        # the owner only: the Members panel


@app.get("/api/health")
async def health() -> dict[str, Any]:
    import os

    return {"status": "ok", "version": os.environ.get("GIT_SHA") or None}


@app.get("/api/status")
async def status_(member: Member = me) -> dict[str, Any]:
    current = await budget_mod.current(member)
    return {"email": member.email, "name": member.display_name, "role": member.role, "budget": current.as_dict(),
            "conversations": await budget_mod.conversations_cost(member.id), "memory_items": await memory_store.count(member_id=member.id)}


@app.get("/api/conversations")
async def conversations(member: Member = me) -> list[dict[str, Any]]:
    rows = await store.conversations(limit=50, member_id=member.id)
    return [{**r, "updated_at": r["updated_at"].isoformat()} for r in rows if r["agent"] == AGENT]


class NewChat(BaseModel):
    title: str | None = Field(default=None, max_length=120)


@app.post("/api/conversations", status_code=status.HTTP_201_CREATED)
async def create(body: NewChat, member: Member = me) -> dict[str, Any]:
    return {"id": await new_conversation(body.title, member=member, store_=_store["files"])}


class Rename(BaseModel):
    title: str = Field(min_length=1, max_length=200)


@app.patch("/api/conversations/{conversation_id}")
async def rename_chat(conversation_id: int, body: Rename, member: Member = me) -> dict[str, Any]:
    """The member's own title for a chat (the sidebar and the header show it)."""
    await _chat(conversation_id, member)
    title = " ".join(body.title.split())[:120]
    if not title:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "the title is empty")
    await store.rename(conversation_id, title)
    return {"id": conversation_id, "title": title}


@app.delete("/api/conversations/{conversation_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_chat(conversation_id: int, member: Member = me) -> None:
    """The chat's words go; its cost stays in the budget (the owner's month, a guest's trial)."""
    await _chat(conversation_id, member)
    await store.erase(conversation_id, mark_agent=f"{AGENT}-deleted")


async def _chat(conversation_id: int, member: Member) -> dict[str, Any]:
    """A Studio chat of this member's; anyone else's is "no such chat" (its existence is not given away)."""
    try:
        chat = await store.get(conversation_id)
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status.HTTP_404_NOT_FOUND, "no such chat") from exc
    if chat["agent"] != AGENT or chat.get("member_id") != member.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "no such chat")
    return chat


@app.get("/api/conversations/{conversation_id}/messages")
async def messages(conversation_id: int, member: Member = me) -> Response:
    await _chat(conversation_id, member)
    every = await store.load_messages(conversation_id)
    ui = VercelAIAdapter.dump_messages(every, sdk_version=6)
    return JSONResponse([m.model_dump(mode="json", by_alias=True) for m in ui])


@app.get("/api/conversations/{conversation_id}/turns")
async def turns(conversation_id: int, member: Member = me) -> list[dict[str, Any]]:
    """Each turn's cost, mode and the agents' totals, in order (the page shows them under each answer)."""
    await _chat(conversation_id, member)
    async with db.session() as s:
        rows = (await s.execute(select(ConversationMessage.seq, ConversationMessage.cost)
                                .where(ConversationMessage.conversation_id == conversation_id)
                                .order_by(ConversationMessage.seq))).all()
    return [{"turn": seq, "cost": cost or {}} for seq, cost in rows]


@app.post("/api/chat/{conversation_id}")
async def chat(conversation_id: int, request: Request, member: Member = me) -> Response:
    """One turn, streamed. The new message is the last user message the browser sends. The answer and the
    agents' live activity (``data-activity``) share one stream; the turn ends with ``data-turn``.
    A guest whose trial is used up gets 402 and no turn; the owner is mailed once."""
    await _chat(conversation_id, member)
    current = await budget_mod.current(member)
    if current.blocked:
        if not (await members_mod.row(member.id) or {}).get("exhausted"):
            await invites.on_exhausted(member, current.spent["total"])
        raise HTTPException(status.HTTP_402_PAYMENT_REQUIRED,
                            f"Your Kirke Studio trial is used up (${current.spent['total']:.2f} of ${current.budget_usd:.2f}). "
                            "Thank you for trying it: the owner has been told.")
    instrument_agents()
    try:
        adapter = await VercelAIAdapter.from_request(request, agent=build_agent(AGENT), sdk_version=6,
                                                     manage_message_history="server")
    except ValidationError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, str(exc)) from exc
    if scope.gated(member):
        text = new_message_text(adapter)
        if text:
            hist = await history_mod.load(conversation_id)
            with trace_attributes(session_id=f"kirke-studio-{conversation_id}", tags=["studio", "scope", member.role],
                                  metadata={"conversation_id": conversation_id, "member_id": member.id}):
                reading = await scope.check(text, previous=last_user_text(hist.messages))
            if reading.get("reject"):
                refusing = replace(adapter, agent=_refusal_agent())
                return refusing.streaming_response(refusal_stream(refusing, conversation_id, member, hist.messages, reading))
    return adapter.streaming_response(turn_stream(adapter, conversation_id, member))


def new_message_text(adapter: VercelAIAdapter) -> str:
    """The text of the member's new message: the last user message the browser sent."""
    messages = getattr(adapter.run_input, "messages", None) or []
    last = messages[-1] if messages else None
    if last is None or getattr(last, "role", None) != "user":
        return ""
    return "\n".join(p.text for p in last.parts if getattr(p, "type", None) == "text" and getattr(p, "text", None)).strip()


def last_user_text(messages: list[Any]) -> str | None:
    """The member's previous message in the chat, so a short follow-up is read with its context."""
    for message in reversed(messages):
        if isinstance(message, ModelRequest):
            for part in reversed(message.parts):
                if isinstance(part, UserPromptPart) and isinstance(part.content, str):
                    return part.content
    return None


_REFUSAL: dict[str, Agent] = {}


def _refusal_agent() -> Agent:
    """An agent with no tools and no instructions: it only carries the fixed answer to the stream."""
    if "agent" not in _REFUSAL:
        _REFUSAL["agent"] = Agent(name="kirke-scope", output_type=str)
    return _REFUSAL["agent"]


def _fixed(text: str) -> FunctionModel:
    async def stream(messages, info):
        yield text

    return FunctionModel(lambda messages, info: ModelResponse(parts=[TextPart(text)]), stream_function=stream,
                         model_name="scope-refusal")


async def refusal_stream(adapter: VercelAIAdapter, conversation_id: int, member: Member,
                         history: list[Any], reading: dict[str, Any]) -> AsyncIterator[Any]:
    """A turn outside the scope: the fixed answer in the member's language, kept in the chat like any turn.
    Its only cost is Jev's reading; Kirke, the memory step and compaction do not run."""
    current = await budget_mod.current(member)
    model_key = scope.scope_model()

    async def on_complete(result):
        turn_messages = result.all_messages()[len(history):]
        cost = {"total_usd": float(reading.get("cost_usd") or 0.0), "mode": current.mode, "model": model_key,
                "scope": {k: reading.get(k) for k in ("in_scope", "p_out", "language")}}
        seq = await store.append(conversation_id, turn_messages, cost=cost, title=_first_text(turn_messages))
        done = {"conversation_id": conversation_id, "turn": seq, "cost_usd": cost["total_usd"], "model": model_key,
                "mode": current.mode, "compacted": None, "notes": ["outside Kirke's scope: fixed answer, no Kirke run"],
                "activity": None, "scope": cost["scope"], "budget": (await budget_mod.current(member)).as_dict()}
        yield DataChunk(type="data-turn", data=done)

    async for chunk in adapter.run_stream(message_history=history, model=_fixed(scope.refusal(reading.get("language"))),
                                          on_complete=on_complete, conversation_id=f"kirke-studio-{conversation_id}"):
        yield chunk


_END = object()


async def turn_stream(adapter: VercelAIAdapter, conversation_id: int, member: Member | None = None) -> AsyncIterator[Any]:
    """The turn as one Langfuse trace and one stream.

    Everything the turn does runs inside the trace ``studio turn``: loading the chat and KZAI's days, the
    Kirke run with its model requests, tools, skills and sub-agents (each a child span or generation, with
    model, tokens and cost), the summary when the chat is compacted. The answer's chunks and the feed's
    events go out in the order they happen."""
    out: asyncio.Queue = asyncio.Queue()
    feed = Feed(queue=out)

    async def run() -> None:
        try:
            async with asyncio.timeout(settings.studio_turn_timeout_s):
                await body()
        except TimeoutError:
            await out.put(ErrorChunk(error_text=f"The turn ran past {settings.studio_turn_timeout_s / 60:g} minutes and was stopped; "
                                       "nothing from it was saved. Ask again, narrower."))
        except BaseException as exc:  # noqa: BLE001 - handed to the reader, which raises it
            await out.put(exc)
        finally:
            flush()
            await out.put(_END)

    async def body() -> None:
        role = member.role if member else "owner"
        with trace_attributes(session_id=f"kirke-studio-{conversation_id}", tags=["studio", "kirke", role],
                              metadata={"conversation_id": conversation_id, "member_id": member.id if member else None,
                                        "member_role": role}):
            async with trace("studio turn", run_type="agent", inputs={"conversation_id": conversation_id}) as root:
                async with trace("prepare", run_type="chain"):
                    prepared = await prepare(conversation_id, member=member, store_=_store["files"])
                state = prepared.state
                current_run.set(state)
                state.studio["trace_id"] = current_trace_id()

                async def on_complete(result):
                    # The adapter puts the owner's message into the history it passes on, so this turn is
                    # everything after the history Studio loaded: the message, the tool calls, the answer.
                    turn_messages = result.all_messages()[len(prepared.history):]
                    done = await finish(prepared, turn_messages, result.usage, title=_first_text(turn_messages),
                                        activity=feed.summary())
                    done["budget"] = (await budget_mod.current(member)).as_dict()
                    done["trace_id"] = state.studio.get("trace_id")
                    root.set({"turn": done["turn"], "cost_usd": done["cost_usd"], "model": done["model"],
                              "mode": done["mode"], "activity": done["activity"]})
                    yield DataChunk(type="data-turn", data=done)

                stream = adapter.run_stream(message_history=prepared.history, deps=state, model=prepared.model,
                                            usage_limits=usage_limits(AGENT), on_complete=on_complete,
                                            conversation_id=f"kirke-studio-{conversation_id}")
                async for chunk in stream:
                    await out.put(chunk)

    token = current_feed.set(feed)
    task = asyncio.create_task(run())       # the run, its tools and its sub-agents see the feed and the trace
    current_feed.reset(token)
    try:
        while True:
            item = await out.get()
            if item is _END:
                break
            if isinstance(item, BaseException):
                raise item
            yield DataChunk(type="data-activity", data=item, transient=True) if isinstance(item, dict) else item
    finally:
        if not task.done():
            task.cancel()


def _first_text(new_messages: list[Any]) -> str | None:
    for message in new_messages:
        for part in getattr(message, "parts", []):
            if getattr(part, "part_kind", "") == "user-prompt" and isinstance(part.content, str):
                return short_title(part.content)
    return None


def short_title(text: str, limit: int = 60) -> str | None:
    """A chat's first title: the first line of the first question, cut at a word near `limit` characters.

    A three-paragraph first message must not become the sidebar entry; the owner can rename the chat anytime.
    """
    line = next((ln for ln in text.splitlines() if ln.strip()), "")
    line = " ".join(line.lstrip("#>*- \t").split())
    if len(line) <= limit:
        return line or None
    cut = line[:limit].rsplit(" ", 1)[0] if " " in line[:limit] else line[:limit]
    return cut.rstrip(",.;:!?-") + "…"


@app.post("/api/conversations/{conversation_id}/compact")
async def compact_now(conversation_id: int, member: Member = me) -> dict[str, Any]:
    await _chat(conversation_id, member)
    current = await budget_mod.current(member)
    return {"compacted": await history_mod.compact(conversation_id, current.mode, force=True)}


# ---- memory ----------------------------------------------------------------------------------------


class NewItem(BaseModel):
    text: str = Field(min_length=1, max_length=600)
    kind: str = "fact"
    tags: list[str] = Field(default_factory=list, max_length=8)
    pinned: bool = False


class EditItem(BaseModel):
    text: str | None = Field(default=None, max_length=600)
    kind: str | None = None
    tags: list[str] | None = None
    pinned: bool | None = None


@app.get("/api/memory")
async def memory_list(q: str | None = None, kind: str | None = None, member: Member = me) -> list[dict[str, Any]]:
    return await (memory_store.search(q, kind=kind, limit=50, member_id=member.id) if q
                  else memory_store.items(kind=kind, member_id=member.id))


@app.post("/api/memory", status_code=status.HTTP_201_CREATED)
async def memory_add(body: NewItem, member: Member = me) -> dict[str, Any]:
    try:
        return await memory_store.remember(body.text, body.kind, tags=body.tags, pinned=body.pinned, evidence=member.role,
                                           member_id=member.id)
    except ValueError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, str(exc)) from exc


@app.patch("/api/memory/{item_id}")
async def memory_edit(item_id: int, body: EditItem, member: Member = me) -> dict[str, Any]:
    try:
        row = await memory_store.update_item(item_id, **body.model_dump(exclude_none=True), member_id=member.id)
    except ValueError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, str(exc)) from exc
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "no such item")
    return row


@app.get("/api/evidence/{evidence_id}")
async def evidence_item(evidence_id: int, member: Member = me) -> dict[str, Any]:
    """One evidence row, for the E12 chips: where the figure came from and what came back. A guest sees only
    evidence from their own chats' runs."""
    from app.infra.db.models import Evidence
    from app.studio.recall import _row

    from app.infra.db.session import session

    async with session() as dbs:
        row = await dbs.get(Evidence, evidence_id)
    if row is None or not await _run_is_mine(row.run_id, member):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "no such evidence")
    return _row(row, chars=4_000)


async def _run_is_mine(run_id: int | None, member: Member) -> bool:
    """The owner sees every run's evidence and files (weekly issues too); a guest only their own chats' runs."""
    if member.is_owner:
        return True
    if run_id is None:
        return False
    from app.infra.db.models import Conversation

    async with db.session() as s:
        owner_id = await s.scalar(select(Conversation.member_id).where(Conversation.run_id == run_id).limit(1))
    return owner_id == member.id


@app.delete("/api/memory/{item_id}")
async def memory_forget(item_id: int, member: Member = me) -> dict[str, Any]:
    if not await memory_store.forget(item_id, member_id=member.id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "no such item")
    return {"forgot": item_id}


# ---- members (the owner's panel) -------------------------------------------------------------------


class NewMember(BaseModel):
    email: str = Field(min_length=3, max_length=320)
    name: str | None = Field(default=None, max_length=120)
    budget_usd: float | None = Field(default=None, ge=0, le=100)


class Budgeted(BaseModel):
    budget_usd: float = Field(ge=0, le=100)


@app.get("/api/members")
async def member_list(_: Member = owner) -> list[dict[str, Any]]:
    return await members_mod.listing()


async def _decided(member: Member) -> dict[str, Any]:
    row = await members_mod.row(member.id)
    assert row is not None
    result = await invites.on_decided(row, welcomed=row["welcomed"])
    return {**(await members_mod.row(member.id) or row), **result}


@app.post("/api/members", status_code=status.HTTP_201_CREATED)
async def member_add(body: NewMember, _: Member = owner) -> dict[str, Any]:
    try:
        member = await members_mod.add(body.email, name=body.name, budget_usd=body.budget_usd)
    except QueueRuleError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, str(exc)) from exc
    return await _decided(member)


@app.post("/api/members/{member_id}/{action}")
async def member_decide(member_id: int, action: str, body: Budgeted | None = None, _: Member = owner) -> dict[str, Any]:
    if action not in ("approve", "reject", "revoke"):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "no such action")
    try:
        member = await members_mod.decide(member_id, action, budget_usd=body.budget_usd if body else None)  # type: ignore[arg-type]
    except QueueRuleError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, str(exc)) from exc
    return await _decided(member)


@app.patch("/api/members/{member_id}")
async def member_budget(member_id: int, body: Budgeted, _: Member = owner) -> dict[str, Any]:
    try:
        member = await members_mod.set_budget(member_id, body.budget_usd)
    except QueueRuleError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, str(exc)) from exc
    return await members_mod.row(member.id) or {}


# ---- files -----------------------------------------------------------------------------------------


@app.get("/api/files/{key:path}")
async def file(key: str, member: Member = me) -> Response:
    """Only what a Studio turn stored: its charts and its files, under a studio run."""
    match = FILE_KEY.fullmatch(key)
    if not match:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "no such file")
    async with db.session() as s:
        run = await s.get(Run, int(match.group(1)))
    if run is None or run.kind != "studio" or not await _run_is_mine(run.id, member):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "no such file")
    try:
        data = await files().get(key)
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status.HTTP_404_NOT_FOUND, "no such file") from exc
    media = mimetypes.guess_type(key)[0] or "application/octet-stream"
    if media.startswith("text/"):
        media += "; charset=utf-8"
    name = key.rsplit("/", 1)[-1]
    disposition = "inline" if media.startswith("image/") else f'attachment; filename="{name}"'
    return Response(data, media_type=media, headers={"Content-Disposition": disposition, "Cache-Control": "private, max-age=86400",
                                                     "X-Content-Type-Options": "nosniff",
                                                     "Content-Security-Policy": "default-src 'none'; style-src 'unsafe-inline'"})


# ---- the web app -----------------------------------------------------------------------------------


@app.get("/{path:path}", include_in_schema=False)
async def web(path: str, _: Member = me) -> Response:
    if path.startswith("api/"):
        raise HTTPException(status.HTTP_404_NOT_FOUND)
    if not DIST.exists():
        return JSONResponse({"error": "the web app is not built: cd studio && npm ci && npm run build"}, status_code=503)
    target = (DIST / path).resolve()
    if path and target.is_file() and DIST.resolve() in target.parents:
        return FileResponse(target)
    return FileResponse(DIST / "index.html", headers={"Cache-Control": "no-cache"})
