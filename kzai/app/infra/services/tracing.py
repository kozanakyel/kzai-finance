"""Langfuse tracing — one place for span shaping, usage reporting and the test guard.

Since 2026-11-09 traces go to Langfuse (OpenTelemetry underneath) instead of LangSmith.
The tree we want, one trace per run with every step a branch under it:

    daily_run BTCUSDT 2026-11-09               scripts/daily_run.py            (session "BTCUSDT 2026-11-09")
    ├── prices                                 PriceAgent → treg calls
    ├── newspaper → daily_newspaper            global edition → discovery searches, editor, beat searches,
    │                                          section writers; coin desk → editor, searches, writers
    ├── sentiment → sentiment_llm_service
    └── crowd → crowd_day
        ├── population
        ├── paper_draws → jev × 38             did each person open the paper?
        ├── persona CAUT-01 … WHALE-03         each → persona_decide_service → the agent's model and tool calls
        └── talk, reflect, month               the evening and the Sunday / month-end notes

    wake BTCUSDT 2026-11-09 08:00              app/crowd/wakes.py              (same session as the day)
    ├── jev × 38                               look / mood / action
    └── persona_wake_service × the ones with something to say

``@traceable`` opens an observation as a child of whatever is current, across
``asyncio.gather`` too (OpenTelemetry context is a contextvar), so the tree falls out of
decorating the entry points; nothing here changes what the code computes. The interface
(``traceable``, ``trace``, ``get_current_run_tree``, ``report_llm_usage``) is the one the
LangSmith version had, so call sites did not change.

Every ``llm`` observation is a Langfuse generation: :func:`report_llm_usage` attaches the
model, token usage (cache reads and writes included) and the cost from
``app/config/pricing.py``, so each model answer is counted once. PydanticAI's own spans stay
off (they would count the same tokens a second time), and so do the spans the Anthropic SDK
writes for its own API calls (``anthropic.messages.create``, scope ``com.anthropic.sdk.python``):
they carry ``gen_ai.*`` attributes, which Langfuse's default filter keeps, so every Claude call
arrived twice with its cost counted twice (:func:`_export`). A person's tool calls are traced in
``ToolRunner.call`` and land under the person's generation.

Anything called on its own (a tool or a search from a script or a test) still opens its own
trace, so what a local check sent can be read in Langfuse.

The environment says where a trace came from: ``KZAI_ENV`` (``server`` on the VPS, set in
deploy/docker-compose.yml), else ``github-actions``, else ``local``; replays and measurements
run on a laptop are ``local`` and stay apart from the server's days.
Free-tier tests run inside :func:`tracing_disabled` (``tests/conftest.py``), so a bare
``pytest`` never creates a client or sends a span.
"""
from __future__ import annotations

import contextvars
import functools
import inspect
import os
from contextlib import asynccontextmanager, contextmanager, nullcontext
from typing import Any, Callable, Iterator

__all__ = [
    "drop_store", "flush", "get_current_run_tree", "provider_of", "report_generation",
    "report_llm_usage", "trace", "trace_attributes", "traceable", "tracing_disabled",
]

_HIDDEN_ARGS = ("store", "search", "writer", "editor_model", "service", "model")
_AS_TYPE = {"llm": "generation", "chain": "chain", "tool": "tool", "retriever": "retriever", "embedding": "embedding"}
_DISABLED: contextvars.ContextVar[bool] = contextvars.ContextVar("kzai_tracing_disabled", default=False)
_PENDING: contextvars.ContextVar[dict | None] = contextvars.ContextVar("kzai_trace_attributes", default=None)
_STATE: dict[str, Any] = {"client": None, "tried": False}


# ── the client ───────────────────────────────────────────────────────────────

def _environment() -> str:
    named = os.getenv("KZAI_ENV", "").strip()
    if named:
        return named
    return "github-actions" if os.getenv("GITHUB_ACTIONS") == "true" else "local"


# Instrumentation scopes whose spans never go to Langfuse. The Anthropic SDK traces each API call
# itself; our own generation around the call already carries the model, tokens and cost.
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
    """Trace-level attributes for everything opened inside: a session groups a day's close and
    its two wake-ups; tags filter traces in the Langfuse UI. Outside any observation they wait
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
        from app.config.pricing import usage_cost

        cost = usage_cost(key, {"input_tokens": usage.get("input", 0), "output_tokens": usage.get("output", 0),
                                "cache_read_tokens": usage.get("cache_read", 0),
                                "cache_write_tokens": usage.get("cache_write", 0)}) if usage else None
        report_generation(key.split(":", 1)[1], usage, cost, {"provider": key.split(":", 1)[0]})
    except Exception:  # noqa: BLE001
        return
