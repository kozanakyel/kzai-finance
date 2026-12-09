"""Langfuse tracing: span shaping, usage reporting and the test guard.

Copied from KZAI (app/infra/services/tracing.py) so both projects trace the same way.
One trace per run, the run id as its session, every step a branch under it:

    weekly run 12                              app/workflows/agentic/common.py
    |-- lead                                   the main agent (Sonnet) and its model calls
    |   |-- assess, ask_desks, write_sections, edit ...   its tool calls
    |   |   |-- desk:flows                     a desk run (Haiku) with its tool calls
    |   |   |   `-- source:flows.etf_flows     fetched, or read from the cache
    |   |   |-- writer:s3, chart:<kind>        a writer run and the charts it draws
    |   |   `-- editor
    |-- render                                 the page and the PDF
    `-- store                                  R2: the draft and the run's record

``trace`` and ``@traceable`` open an observation as a child of whatever is current, across
``asyncio.gather`` too (OpenTelemetry context is a contextvar). PydanticAI's own spans (agent
runs, every model request as a generation with its tokens and cost, every tool call) join the
same trace through :func:`instrument_agents`. An agent observation of ours carries the run's
totals and our own cost estimate as metadata only. The spans the Anthropic SDK writes for its own
API calls (``anthropic.messages.create``, scope ``com.anthropic.sdk.python``) are not sent: PydanticAI's
model request already carries the call with its tokens and cost, and both carry ``gen_ai.*``
attributes, which Langfuse's default filter keeps (:func:`_export`).

Anything called on its own (a source fetch or a desk from a script or a test) still opens its own
trace, so what a local check sent can be read in Langfuse. Tests that need no trace run inside :func:`tracing_disabled`. :func:`trace_summary` reads a trace
back through Langfuse's v2 observations API (the v1 trace endpoints were removed on 2026-11-16).
"""
from __future__ import annotations

import contextvars
import functools
import inspect
import os
from contextlib import asynccontextmanager, contextmanager, nullcontext
from typing import Any, Callable, Iterator

__all__ = [
    "current_trace_id", "drop_store", "flush", "get_current_run_tree", "provider_of", "report_generation",
    "report_llm_usage", "trace", "trace_attributes", "traceable", "tracing_disabled",
]

_HIDDEN_ARGS = ("store", "search", "writer", "editor_model", "service", "model")
_AS_TYPE = {"llm": "generation", "chain": "chain", "tool": "tool", "retriever": "retriever", "embedding": "embedding",
            "agent": "agent", "guardrail": "guardrail"}
_DISABLED: contextvars.ContextVar[bool] = contextvars.ContextVar("kirke_tracing_disabled", default=False)
_PENDING: contextvars.ContextVar[dict | None] = contextvars.ContextVar("kirke_trace_attributes", default=None)
_STATE: dict[str, Any] = {"client": None, "tried": False}


# ── the client ───────────────────────────────────────────────────────────────

def _environment() -> str:
    return os.getenv("KIRKE_ENV", "local")


# Instrumentation scopes whose spans never go to Langfuse. The Anthropic SDK traces each API call
# itself; PydanticAI's model request around it already carries the model, tokens and cost.
_DROPPED_SCOPES = ("com.anthropic.sdk.python",)


def _export(span) -> bool:
    """Langfuse's default export filter, minus the scopes in ``_DROPPED_SCOPES`` unless the span
    ended in an error: a failed Claude call (a 429, an overload) carries no tokens or cost, and its
    ``error.type`` and HTTP status say why the call went to the backup model."""
    from langfuse.span_filter import is_default_export_span
    from opentelemetry.trace import StatusCode

    scope = getattr(span, "instrumentation_scope", None)
    if scope is not None and scope.name in _DROPPED_SCOPES:
        status = getattr(span, "status", None)
        return status is not None and status.status_code == StatusCode.ERROR
    return is_default_export_span(span)


def _client():
    """The Langfuse client, created on first use; ``None`` when tracing is off or unconfigured."""
    if _DISABLED.get():
        return None
    if not _STATE["tried"]:
        _STATE["tried"] = True
        try:
            from app.config.settings import settings

            if settings.langfuse_tracing_enabled and settings.langfuse_public_key and settings.langfuse_secret_key:
                from langfuse import Langfuse

                _STATE["client"] = Langfuse(
                    public_key=settings.langfuse_public_key, secret_key=settings.langfuse_secret_key,
                    base_url=settings.langfuse_base_url, environment=_environment(),
                    should_export_span=_export,
                )
        except Exception:  # noqa: BLE001 - telemetry must never stop a run
            _STATE["client"] = None
    return _STATE["client"]


@contextmanager
def tracing_disabled() -> Iterator[None]:
    """No client, no spans inside this block (the free test tier)."""
    token = _DISABLED.set(True)
    try:
        yield
    finally:
        _DISABLED.reset(token)


def instrument_agents() -> bool:
    """Send every PydanticAI agent run, model request (with its tokens) and tool call to Langfuse.

    PydanticAI emits OpenTelemetry spans; the Langfuse client registered the tracer provider when
    it was created, so the spans land in the same trace as the observations opened here (the lead,
    each desk, writer and editor run, every tool call, the render and the store steps). Idempotent;
    ``False`` when tracing is off or unconfigured."""
    if _STATE.get("instrumented"):
        return True
    if _client() is None:
        return False
    try:
        from pydantic_ai import Agent
        from pydantic_ai.agent import InstrumentationSettings

        Agent.instrument_all(InstrumentationSettings(include_content=True))
        _STATE["instrumented"] = True
    except Exception:  # noqa: BLE001 - telemetry must never stop a run
        return False
    return True


def flush() -> None:
    """Send what is buffered. Call before a short-lived process exits."""
    client = _STATE["client"]
    if client is not None and not _DISABLED.get():
        try:
            client.flush()
        except Exception:  # noqa: BLE001
            pass


def _inside_observation() -> bool:
    """Whether an observation is open here. Asked of OpenTelemetry directly: the Langfuse
    client's own getter logs a warning every time the answer is no."""
    from opentelemetry import trace as otel_trace

    return otel_trace.get_current_span().get_span_context().is_valid


# ── shaping inputs ───────────────────────────────────────────────────────────

def drop_store(inputs: dict[str, Any]) -> dict[str, Any]:
    """``process_inputs`` for chain spans: never serialise a DataStore or a client."""
    return {k: ("<injected>" if k in _HIDDEN_ARGS else v) for k, v in inputs.items()}


def _inputs(fn: Callable, args: tuple, kwargs: dict, process_inputs: Callable | None) -> Any:
    try:
        bound = inspect.signature(fn).bind_partial(*args, **kwargs)
        data: Any = {k: v for k, v in bound.arguments.items() if k not in ("self", "cls")}
    except Exception:  # noqa: BLE001
        data = {"args": args, "kwargs": kwargs}
    if process_inputs is not None:
        try:
            data = process_inputs(data)
        except Exception:  # noqa: BLE001
            pass
    return data


# ── observations ─────────────────────────────────────────────────────────────

@contextmanager
def _observation(client, name: str, as_type: str, inputs: Any, metadata: dict, tags: list[str] | None):
    """A child of the current observation, or a new trace when there is none. A root also
    names the trace and carries the tags at trace level."""
    root = not _inside_observation()
    if root:
        pending = _PENDING.get() or {}
        attrs = _propagate(session_id=pending.get("session_id"), metadata=pending.get("metadata"),
                           tags=list(dict.fromkeys([*(pending.get("tags") or []), *(tags or [])])), trace_name=name)
    else:
        attrs = nullcontext()
    with attrs:
        with client.start_as_current_observation(name=name, as_type=as_type, input=inputs,
                                                 metadata=metadata or None) as obs:
            yield obs


def _propagate(**kwargs):
    from langfuse import propagate_attributes

    return propagate_attributes(**{k: v for k, v in kwargs.items() if v})


def _output(out: Any, process_outputs: Callable | None) -> Any:
    if process_outputs is None:
        return out
    try:
        return process_outputs(out)
    except Exception:  # noqa: BLE001
        return None


def traceable(func: Callable | None = None, *, run_type: str = "chain", name: str | None = None,
              tags: list[str] | None = None, metadata: dict | None = None,
              process_inputs: Callable | None = None, process_outputs: Callable | None = None, **_ignored):
    """Wrap a sync or async function in an observation named ``name`` (default: the function)."""

    def decorate(fn: Callable) -> Callable:
        span_name = name or fn.__name__
        as_type = _AS_TYPE.get(run_type, "span")
        meta = {**(metadata or {}), **({"tags": list(tags)} if tags else {})}

        if inspect.iscoroutinefunction(fn):
            @functools.wraps(fn)
            async def awrapper(*args, **kwargs):
                client = _client()
                if client is None:
                    return await fn(*args, **kwargs)
                with _observation(client, span_name, as_type, _inputs(fn, args, kwargs, process_inputs), meta, tags) as obs:
                    try:
                        out = await fn(*args, **kwargs)
                    except Exception as exc:
                        _fail(obs, exc)
                        raise
                    _safe_update(obs, output=_output(out, process_outputs))
                    return out
            return awrapper

        @functools.wraps(fn)
        def wrapper(*args, **kwargs):
            client = _client()
            if client is None:
                return fn(*args, **kwargs)
            with _observation(client, span_name, as_type, _inputs(fn, args, kwargs, process_inputs), meta, tags) as obs:
                try:
                    out = fn(*args, **kwargs)
                except Exception as exc:
                    _fail(obs, exc)
                    raise
                _safe_update(obs, output=_output(out, process_outputs))
                return out
        return wrapper

    return decorate(func) if func is not None else decorate


def _safe_update(obs, **kwargs) -> None:
    try:
        obs.update(**{k: v for k, v in kwargs.items() if v is not None})
    except Exception:  # noqa: BLE001 - telemetry must never break a call
        pass


def _fail(obs, exc: BaseException) -> None:
    _safe_update(obs, level="ERROR", status_message=f"{type(exc).__name__}: {exc}")


class _Span:
    """What call sites hold: ``set(outputs=...)``, ``add_metadata({...})``, ``add_tags([...])``."""

    def __init__(self, obs) -> None:
        self._obs = obs
        self._labels: list[str] = []

    def set(self, outputs: Any = None, **_ignored) -> None:
        _safe_update(self._obs, output=outputs)

    def add_metadata(self, metadata: dict) -> None:
        _safe_update(self._obs, metadata=metadata)

    def add_tags(self, tags: list[str]) -> None:
        self._labels += [t for t in tags if t and t not in self._labels]
        _safe_update(self._obs, metadata={"labels": list(self._labels)})


class _Current(_Span):
    """The current observation, reached through the client (no handle was kept)."""

    def __init__(self, client) -> None:
        super().__init__(None)
        self._client = client

    def set(self, outputs: Any = None, **_ignored) -> None:
        if outputs is not None:
            self._update(output=outputs)

    def add_metadata(self, metadata: dict) -> None:
        self._update(metadata=metadata)

    def add_tags(self, tags: list[str]) -> None:
        self._labels += [t for t in tags if t and t not in self._labels]
        self._update(metadata={"labels": list(self._labels)})

    def _update(self, **kwargs) -> None:
        try:
            self._client.update_current_span(**kwargs)
        except Exception:  # noqa: BLE001
            pass


def get_current_run_tree() -> _Span | None:
    """The current observation, or ``None`` when tracing is off or nothing is open."""
    client = _client()
    if client is None:
        return None
    try:
        return _Current(client) if _inside_observation() else None
    except Exception:  # noqa: BLE001
        return None


class _NullSpan(_Span):
    def __init__(self) -> None:
        super().__init__(None)

    def set(self, outputs: Any = None, **_ignored) -> None:
        return None

    def add_metadata(self, metadata: dict) -> None:
        return None

    def add_tags(self, tags: list[str]) -> None:
        return None


@asynccontextmanager
async def trace(name: str, run_type: str = "chain", tags: list[str] | None = None, inputs: Any = None,
                metadata: dict | None = None, **_ignored):
    """``async with trace(...) as span:`` — an observation around a block."""
    client = _client()
    as_type = _AS_TYPE.get(run_type, "span")
    if client is None:
        yield _NullSpan()
        return
    meta = {**(metadata or {}), **({"tags": list(tags)} if tags else {})}
    with _observation(client, name, as_type, inputs, meta, tags) as obs:
        yield _Span(obs)


@contextmanager
def trace_attributes(session_id: str | None = None, tags: list[str] | None = None, metadata: dict | None = None):
    """Trace-level attributes for everything opened inside: a session groups one report's steps; tags filter traces in the Langfuse UI. Outside any observation they wait
    for the next root and are set on it; inside one they apply at once."""
    client = _client()
    if client is None:
        yield
        return
    meta = {k: str(v) for k, v in (metadata or {}).items()} or None
    if not _inside_observation():
        token = _PENDING.set({"session_id": session_id, "tags": tags, "metadata": meta})
        try:
            yield
        finally:
            _PENDING.reset(token)
        return
    try:
        ctx = _propagate(session_id=session_id, tags=tags, metadata=meta)
    except Exception:  # noqa: BLE001
        ctx = nullcontext()
    with ctx:
        yield


async def trace_summary(trace_id: str) -> dict[str, Any]:
    """What Langfuse holds for one trace: its link, and its observations counted by type and name,
    with the model calls' tokens and cost. Read through Langfuse's v2 observations API
    (``GET /api/public/v2/observations?traceId=...``, a page of at most 1,000 rows at a time,
    followed by ``meta.cursor``)."""
    import httpx

    from app.config.settings import settings

    if not (settings.langfuse_public_key and settings.langfuse_secret_key):
        return {"ok": False, "error": "Langfuse keys are not set"}
    base = settings.langfuse_base_url.rstrip("/")
    observations: list[dict[str, Any]] = []
    params: dict[str, Any] = {"traceId": trace_id, "fields": "core,basic,usage", "limit": 1000}
    async with httpx.AsyncClient(timeout=60.0, auth=(settings.langfuse_public_key, settings.langfuse_secret_key)) as client:
        while True:
            answer = await client.get(f"{base}/api/public/v2/observations", params=params)
            if answer.status_code != 200:
                return {"ok": False, "error": f"Langfuse answered HTTP {answer.status_code}"}
            page = answer.json()
            observations += page.get("data") or []
            cursor = (page.get("meta") or {}).get("cursor")
            if not cursor or not page.get("data"):
                break
            params["cursor"] = cursor
    if not observations:
        return {"ok": False, "error": "Langfuse has no observations for this trace"}
    root = next((o for o in observations if not o.get("parentObservationId")), observations[-1])
    data = {"projectId": root.get("projectId"), "name": root.get("name")}
    by_type: dict[str, int] = {}
    by_name: dict[str, int] = {}
    tokens_in = tokens_out = tokens_cached = tokens_cache_written = 0
    cost = 0.0
    for obs in observations:
        by_type[obs.get("type") or "?"] = by_type.get(obs.get("type") or "?", 0) + 1
        name = (obs.get("name") or "?").split(":")[0]
        by_name[name] = by_name.get(name, 0) + 1
        usage = obs.get("usageDetails") or {}
        tokens_in += int(usage.get("input") or 0)
        tokens_out += int(usage.get("output") or 0)
        tokens_cached += int(usage.get("input_cached_tokens") or 0)
        tokens_cache_written += int(usage.get("input_cache_creation") or 0)
        cost += float(obs.get("totalCost") or 0)
    return {"ok": True, "url": f"{base}/project/{data.get('projectId')}/traces/{trace_id}", "name": data.get("name"),
            "observations": len(observations), "by_type": by_type, "by_name": dict(sorted(by_name.items(), key=lambda kv: -kv[1])),
            "input_tokens": tokens_in, "cached_input_tokens": tokens_cached, "cache_written_tokens": tokens_cache_written,
            "output_tokens": tokens_out, "langfuse_cost_usd": round(cost, 4)}


def current_trace_id() -> str | None:
    """The id of the trace open here, to store on the report row; ``None`` without tracing."""
    client = _client()
    if client is None:
        return None
    try:
        return client.get_current_trace_id() if _inside_observation() else None
    except Exception:  # noqa: BLE001
        return None


# ── usage and cost ───────────────────────────────────────────────────────────

def provider_of(service: Any) -> str:
    """'OpenAIService' → 'openai'; falls back to the lower-cased class name. A service
    with a backup says who answered its last call."""
    current = getattr(service, "current_provider", None)
    if isinstance(current, str) and current:
        return current
    name = type(service).__name__.lower()
    for known in ("openai", "perplexity", "xai", "anthropic"):
        if known in name:
            return known
    return name.removesuffix("service") or name


def _usage_of(service: Any) -> dict[str, int]:
    getter = getattr(service, "get_last_usage", None)
    usage = getter() if callable(getter) else None
    if not usage:
        return {}
    tokens_in = int(usage.get("input_tokens") or usage.get("prompt_tokens") or 0)
    tokens_out = int(usage.get("output_tokens") or usage.get("completion_tokens") or 0)
    if not tokens_in and not tokens_out:
        return {}
    out: dict[str, int] = {"input": tokens_in, "output": tokens_out,
                           "total": int(usage.get("total_tokens") or (tokens_in + tokens_out))}
    for src, dst in (("cache_read_tokens", "cache_read"), ("cache_write_tokens", "cache_write"),
                     ("reasoning_tokens", "reasoning")):
        if usage.get(src):
            out[dst] = int(usage[src])
    return out


def report_generation(model: str, usage: dict[str, int] | None = None, cost_usd: float | None = None,
                      metadata: dict | None = None) -> None:
    """Attach the model, tokens and cost to the current generation. A no-op without one."""
    client = _client()
    if client is None:
        return
    try:
        client.update_current_generation(
            model=model, usage_details=usage or None,
            cost_details={"total": float(cost_usd)} if cost_usd is not None else None,
            metadata=metadata or None,
        )
    except Exception:  # noqa: BLE001 - telemetry must never break a call
        return


def report_llm_usage(service: Any, model: str) -> None:
    """Provider, model, token usage and our own cost estimate on the current generation."""
    if _client() is None:
        return
    try:
        answered = getattr(service, "answered_model", None)
        key = answered if isinstance(answered, str) and ":" in answered else f"{provider_of(service)}:{model}"
        usage = _usage_of(service)
        from app.infra.llm.pricing import usage_cost

        cost = usage_cost(key, {"input_tokens": usage.get("input", 0), "output_tokens": usage.get("output", 0),
                                "cache_read_tokens": usage.get("cache_read", 0),
                                "cache_write_tokens": usage.get("cache_write", 0)}) if usage else None
        report_generation(key.split(":", 1)[1], usage, cost, {"provider": key.split(":", 1)[0]})
    except Exception:  # noqa: BLE001
        return
