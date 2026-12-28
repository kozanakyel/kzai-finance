"""Record the HTTP body of every model request, from inside the client that sends it.

The hook sits on the HTTP client, below PydanticAI and the provider SDKs, so it sees what leaves the
machine: system prompt, messages, tool definitions, max_tokens, effort, cache marks, each turn of a
tool loop, an SDK retry, and the same call sent to the backup model. Nothing is rebuilt from code.

Headers are never read, except the provider's request id on the answer. The API key travels in a
header, so it is out of reach by construction; ``guard`` checks the bodies as well.

A hook never raises: whatever goes wrong here, the person's call goes on.
"""
from __future__ import annotations

import contextvars
import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

REQUEST_ID_HEADERS = ("request-id", "x-request-id")
_CURRENT: contextvars.ContextVar[Call | None] = contextvars.ContextVar("kzai_model_call", default=None)


def _now() -> datetime:
    return datetime.now(UTC)


@dataclass
class Exchange:
    """One HTTP request and its answer, if one came."""

    seq: int
    host: str
    path: str
    body: bytes
    sent_at: datetime = field(default_factory=_now)
    finished_at: datetime | None = None
    status: int | None = None         # None: no answer arrived (timeout, lost connection)
    answer: bytes | None = None
    request_id: str | None = None


@dataclass
class Call:
    """One person's decision: every request made for it, in order, and whose it is."""

    population_id: str
    persona_code: str
    symbol: str
    simulation_date: str
    task: str
    prompt_version: str
    input_hash: str = ""              # what persona_days stores; filled when the call returns
    run_id: uuid.UUID | None = None
    experiment_id: str | None = None  # e.g. "pilot-f"; None for the live crowd
    arm: str | None = None
    code_version: str = ""
    call_id: uuid.UUID = field(default_factory=uuid.uuid4)
    exchanges: list[Exchange] = field(default_factory=list)
    problems: list[str] = field(default_factory=list)


@contextmanager
def recording(call: Call) -> Iterator[Call]:
    """Requests sent inside this block belong to ``call``, also when 38 people run at once."""
    token = _CURRENT.set(call)
    try:
        yield call
    finally:
        _CURRENT.reset(token)


async def _on_request(request: Any) -> None:
    call = _CURRENT.get()
    if call is None:
        return
    try:
        exchange = Exchange(len(call.exchanges) + 1, request.url.host, request.url.path, await request.aread())
        call.exchanges.append(exchange)
        request.extensions = {**request.extensions, "kzai_exchange": exchange}
    except Exception as exc:  # noqa: BLE001 - recording must never cost a call
        call.problems.append(f"request not recorded: {type(exc).__name__}")


async def _on_response(response: Any) -> None:
    call = _CURRENT.get()
    exchange = response.request.extensions.get("kzai_exchange") if call is not None else None
    if exchange is None:
        return
    try:
        exchange.status = response.status_code
        exchange.request_id = next((response.headers[h] for h in REQUEST_ID_HEADERS if h in response.headers), None)
        if "event-stream" not in response.headers.get("content-type", ""):
            exchange.answer = await response.aread()
    except Exception as exc:  # noqa: BLE001
        call.problems.append(f"answer not recorded: {type(exc).__name__}")
    exchange.finished_at = _now()


def attach(client: Any) -> Any:
    """Add the two hooks to an httpx client and return it."""
    hooks = client.event_hooks
    client.event_hooks = {"request": [*hooks["request"], _on_request], "response": [*hooks["response"], _on_response]}
    return client
