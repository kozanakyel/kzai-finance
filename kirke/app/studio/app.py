"""Kirke Studio: the owner's web chat with Kirke. Its own container (kirke-studio), behind Cloudflare Access.

    uvicorn app.studio.app:app --host 0.0.0.0 --port 8200        (main.py studio)

    GET    /api/health                       liveness (no login)
    GET    /api/status                       the owner, the month's budget and mode, cost per chat
    GET    /api/conversations                the latest chats
    POST   /api/conversations                a new chat -> {id}
    GET    /api/conversations/{id}/messages  every turn, as UI messages (text, tool calls and their cards)
    GET    /api/conversations/{id}/turns     each turn's cost, model mode and the agents' totals
    PATCH  /api/conversations/{id}           rename a chat
    DELETE /api/conversations/{id}           wipe a chat's words, keep its cost
    GET    /api/evidence/{id}                one evidence row (source, url, time, data)
    POST   /api/chat/{id}                    one turn: the owner's message in, Kirke's answer and the agents' activity streamed (SSE)
    GET    /api/memory                       what is kept;  POST adds, PATCH edits, DELETE forgets
    GET    /api/files/{key}                  a chart or file a Studio turn stored (R2), behind the login
    GET    /*                                the web app (studio/dist), if it was built

The stream is plain Server-Sent Events from this app, in the AI SDK's data-stream format, which
Pydantic AI writes itself (pydantic_ai.ui.vercel_ai); the browser reads it with a small reader of our
own (studio/src/stream.ts), no client library. History stays on the server
(``manage_message_history='server'``): the browser sends only the new message.

Unlike kirke-api, this app holds model keys, so it is never reachable without the owner's login.
"""
from __future__ import annotations

import asyncio
import mimetypes
import re
from contextlib import asynccontextmanager
from typing import Any, AsyncIterator

from fastapi import Depends, FastAPI, HTTPException, Request, status
from fastapi.responses import FileResponse, JSONResponse, Response
from pydantic import BaseModel, Field, ValidationError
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
from app.studio import budget as budget_mod
from app.studio.activity import Feed, current_feed
from app.studio import history as history_mod
from app.studio import memory as memory_store
from app.studio.auth import require_owner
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
owner = Depends(require_owner)


@app.get("/api/health")
async def health() -> dict[str, Any]:
    import os

    return {"status": "ok", "version": os.environ.get("GIT_SHA") or None}


@app.get("/api/status")
async def status_(email: str = owner) -> dict[str, Any]:
    current = await budget_mod.current()
    return {"owner": email, "name": settings.studio_owner_name, "budget": current.as_dict(), "conversations": await budget_mod.conversations_cost(),
            "memory_items": await memory_store.count()}


@app.get("/api/conversations")
async def conversations(_: str = owner) -> list[dict[str, Any]]:
    rows = await store.conversations(limit=50)
    return [{**r, "updated_at": r["updated_at"].isoformat()} for r in rows if r["agent"] == AGENT]


class NewChat(BaseModel):
    title: str | None = Field(default=None, max_length=120)


@app.post("/api/conversations", status_code=status.HTTP_201_CREATED)
async def create(body: NewChat, _: str = owner) -> dict[str, Any]:
    return {"id": await new_conversation(body.title, store_=_store["files"])}


class Rename(BaseModel):
    title: str = Field(min_length=1, max_length=200)


@app.patch("/api/conversations/{conversation_id}")
async def rename_chat(conversation_id: int, body: Rename, _: str = owner) -> dict[str, Any]:
    """The owner's own title for a chat (the sidebar and the header show it)."""
    await _chat(conversation_id)
    title = " ".join(body.title.split())[:120]
    if not title:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "the title is empty")
    await store.rename(conversation_id, title)
    return {"id": conversation_id, "title": title}


@app.delete("/api/conversations/{conversation_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_chat(conversation_id: int, _: str = owner) -> None:
    """The chat's words go; its cost stays in the month's budget."""
    await _chat(conversation_id)
    await store.erase(conversation_id, mark_agent=f"{AGENT}-deleted")


async def _chat(conversation_id: int) -> dict[str, Any]:
    try:
        chat = await store.get(conversation_id)
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status.HTTP_404_NOT_FOUND, "no such chat") from exc
    if chat["agent"] != AGENT:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "no such chat")
    return chat


@app.get("/api/conversations/{conversation_id}/messages")
async def messages(conversation_id: int, _: str = owner) -> Response:
    await _chat(conversation_id)
    every = await store.load_messages(conversation_id)
    ui = VercelAIAdapter.dump_messages(every, sdk_version=6)
    return JSONResponse([m.model_dump(mode="json", by_alias=True) for m in ui])


@app.get("/api/conversations/{conversation_id}/turns")
async def turns(conversation_id: int, _: str = owner) -> list[dict[str, Any]]:
    """Each turn's cost, mode and the agents' totals, in order (the page shows them under each answer)."""
    await _chat(conversation_id)
    async with db.session() as s:
        rows = (await s.execute(select(ConversationMessage.seq, ConversationMessage.cost)
                                .where(ConversationMessage.conversation_id == conversation_id)
                                .order_by(ConversationMessage.seq))).all()
    return [{"turn": seq, "cost": cost or {}} for seq, cost in rows]


@app.post("/api/chat/{conversation_id}")
async def chat(conversation_id: int, request: Request, _: str = owner) -> Response:
    """One turn, streamed. The new message is the last user message the browser sends. The answer and the
    agents' live activity (``data-activity``) share one stream; the turn ends with ``data-turn``."""
    await _chat(conversation_id)
    instrument_agents()
    try:
        adapter = await VercelAIAdapter.from_request(request, agent=build_agent(AGENT), sdk_version=6,
                                                     manage_message_history="server")
    except ValidationError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, str(exc)) from exc
    return adapter.streaming_response(turn_stream(adapter, conversation_id))


_END = object()


async def turn_stream(adapter: VercelAIAdapter, conversation_id: int) -> AsyncIterator[Any]:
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
        with trace_attributes(session_id=f"kirke-studio-{conversation_id}", tags=["studio", "kirke"],
                              metadata={"conversation_id": conversation_id}):
            async with trace("studio turn", run_type="agent", inputs={"conversation_id": conversation_id}) as root:
                async with trace("prepare", run_type="chain"):
                    prepared = await prepare(conversation_id, store_=_store["files"])
                state = prepared.state
                current_run.set(state)
                state.studio["trace_id"] = current_trace_id()

                async def on_complete(result):
                    # The adapter puts the owner's message into the history it passes on, so this turn is
                    # everything after the history Studio loaded: the message, the tool calls, the answer.
                    turn_messages = result.all_messages()[len(prepared.history):]
                    done = await finish(prepared, turn_messages, result.usage, title=_first_text(turn_messages),
                                        activity=feed.summary())
                    done["budget"] = (await budget_mod.current()).as_dict()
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
async def compact_now(conversation_id: int, _: str = owner) -> dict[str, Any]:
    await _chat(conversation_id)
    current = await budget_mod.current()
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
async def memory_list(q: str | None = None, kind: str | None = None, _: str = owner) -> list[dict[str, Any]]:
    return await (memory_store.search(q, kind=kind, limit=50) if q else memory_store.items(kind=kind))


@app.post("/api/memory", status_code=status.HTTP_201_CREATED)
async def memory_add(body: NewItem, _: str = owner) -> dict[str, Any]:
    try:
        return await memory_store.remember(body.text, body.kind, tags=body.tags, pinned=body.pinned, evidence="owner")
    except ValueError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, str(exc)) from exc


@app.patch("/api/memory/{item_id}")
async def memory_edit(item_id: int, body: EditItem, _: str = owner) -> dict[str, Any]:
    try:
        row = await memory_store.update_item(item_id, **body.model_dump(exclude_none=True))
    except ValueError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, str(exc)) from exc
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "no such item")
    return row


@app.get("/api/evidence/{evidence_id}")
async def evidence_item(evidence_id: int, _: str = owner) -> dict[str, Any]:
    """One evidence row, for the E12 chips: where the figure came from and what came back."""
    from app.infra.db.models import Evidence
    from app.studio.recall import _row

    from app.infra.db.session import session

    async with session() as dbs:
        row = await dbs.get(Evidence, evidence_id)
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "no such evidence")
    return _row(row, chars=4_000)


@app.delete("/api/memory/{item_id}")
async def memory_forget(item_id: int, _: str = owner) -> dict[str, Any]:
    if not await memory_store.forget(item_id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "no such item")
    return {"forgot": item_id}


# ---- files -----------------------------------------------------------------------------------------


@app.get("/api/files/{key:path}")
async def file(key: str, _: str = owner) -> Response:
    """Only what a Studio turn stored: its charts and its files, under a studio run."""
    match = FILE_KEY.fullmatch(key)
    if not match:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "no such file")
    async with db.session() as s:
        run = await s.get(Run, int(match.group(1)))
    if run is None or run.kind != "studio":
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
async def web(path: str, _: str = owner) -> Response:
    if path.startswith("api/"):
        raise HTTPException(status.HTTP_404_NOT_FOUND)
    if not DIST.exists():
        return JSONResponse({"error": "the web app is not built: cd studio && npm ci && npm run build"}, status_code=503)
    target = (DIST / path).resolve()
    if path and target.is_file() and DIST.resolve() in target.parents:
        return FileResponse(target)
    return FileResponse(DIST / "index.html", headers={"Cache-Control": "no-cache"})
