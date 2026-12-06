"""File storage: a put retries a transient failure, and the real R2 bucket through the deployed site Worker."""
from __future__ import annotations

import logging

import httpx
import pytest

from app.config.settings import settings
from app.infra.storage import site as site_mod
from app.infra.storage.base import new_code, new_rid, public_url, report_prefix, report_storage
from app.infra.storage.site import SiteStorage
from app.shared.clock import today
from app.shared.errors import ExternalAPIError

KEY = "weekly/drafts/" + "a" * 24 + "/report.pdf"
PDF = b"%PDF-1.7 a test document"


async def _round_trip(storage) -> None:
    prefix = report_prefix(new_code(), today(), new_rid())
    try:
        assert not await storage.exists(f"{prefix}/index.html")
        await storage.put(f"{prefix}/index.html", "<p>Kirke şğı</p>".encode("utf-8"), "text/html; charset=utf-8")
        await storage.put(f"{prefix}/c1.png", b"\x89PNG\r\n\x1a\n", "image/png")
        assert await storage.exists(f"{prefix}/index.html")
        assert (await storage.get(f"{prefix}/index.html")).decode("utf-8") == "<p>Kirke şğı</p>"
        assert await storage.get(f"{prefix}/c1.png") == b"\x89PNG\r\n\x1a\n"
    finally:
        assert await storage.delete_prefix(prefix) == 2
    assert not await storage.exists(f"{prefix}/index.html")


def test_keys_follow_the_bucket_layout():
    code, rid = new_code(), new_rid()
    assert len(code) == 8 and len(rid) == 6
    assert report_prefix("p7m2x9kd", today().replace(year=2026, month=11, day=14), "k7f3q9") == "u/p7m2x9kd/261114-k7f3q9"
    assert public_url("https://kirkeai.org/", "p7m2x9kd", today().replace(year=2026, month=11, day=14), "k7f3q9") \
        == "https://kirkeai.org/r/p7m2x9kd/261114-k7f3q9"


async def test_r2_through_the_site_worker():
    if not settings.kirke_api_key:
        pytest.skip("KIRKE_API_KEY is not set")
    url = SiteStorage().base_url
    await _round_trip(SiteStorage(url))
    with pytest.raises(ExternalAPIError):                         # a key outside the layout is refused
        await SiteStorage(url).put("somewhere/else.txt", b"x", "text/plain")
    with pytest.raises(ExternalAPIError):                         # and so is a wrong desk key
        await SiteStorage(url, key="wrong").put(f"{report_prefix(new_code(), today(), new_rid())}/index.html", b"x", "text/html")


def test_the_only_store_is_r2():
    assert isinstance(report_storage(), SiteStorage)


class _Warnings(logging.Handler):
    def __init__(self) -> None:
        super().__init__(level=logging.WARNING)
        self.messages: list[str] = []

    def emit(self, record: logging.LogRecord) -> None:
        self.messages.append(record.getMessage())


def _install(monkeypatch, script: list):
    """A Worker that answers ``script`` one response at a time: an HTTP status, ``(status, body)``, or an error."""
    waits: list[float] = []
    seen: list[tuple[str, str, bytes, str | None, str | None]] = []

    async def sleep(seconds: float) -> None:
        waits.append(seconds)

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append((request.method, request.url.path, request.content,
                     request.headers.get("content-type"), request.headers.get("authorization")))
        step = script.pop(0)
        if isinstance(step, BaseException):
            raise step
        status, body = step if isinstance(step, tuple) else (step, b"")
        if status == 200:
            return httpx.Response(200, json={"key": request.url.path.removeprefix("/api/files/")})
        return httpx.Response(status, content=body)

    real = httpx.AsyncClient

    def factory(*args, **kwargs):
        kwargs["transport"] = httpx.MockTransport(handler)
        return real(*args, **kwargs)

    monkeypatch.setattr(site_mod.asyncio, "sleep", sleep)
    monkeypatch.setattr(site_mod.httpx, "AsyncClient", factory)
    return waits, seen


def _storage() -> SiteStorage:
    return SiteStorage("https://kirkeai.org", key="desk-key")


async def test_a_put_that_fails_twice_then_succeeds(monkeypatch):
    script = [(503, b"error code: 10043"), (503, b'{"error":"storage_unavailable"}'), 200]
    waits, seen = _install(monkeypatch, script)
    caught = _Warnings()
    logging.getLogger("kirke.storage.site").addHandler(caught)
    try:
        assert await _storage().put(KEY, PDF, "application/pdf") == KEY
    finally:
        logging.getLogger("kirke.storage.site").removeHandler(caught)
    assert waits == [1.0, 2.0]
    assert len(seen) == 3
    assert {call[0] for call in seen} == {"PUT"}
    assert {call[1] for call in seen} == {f"/api/files/{KEY}"}
    assert {call[2] for call in seen} == {PDF}
    assert {call[3] for call in seen} == {"application/pdf"}
    assert {call[4] for call in seen} == {"Bearer desk-key"}
    assert len(caught.messages) == 2
    assert all("retrying" in message and KEY in message and "HTTP 503" in message for message in caught.messages)


@pytest.mark.parametrize("status", [500, 502, 504])
async def test_each_retryable_status_is_tried_again(monkeypatch, status):
    waits, seen = _install(monkeypatch, [status, 200])
    assert await _storage().put(KEY, b"x", "text/plain") == KEY
    assert waits == [1.0] and len(seen) == 2


@pytest.mark.parametrize("status", [400, 403, 404, 422, 429, 501])
async def test_a_refusal_is_not_retried(monkeypatch, status):
    waits, seen = _install(monkeypatch, [status, 200])
    with pytest.raises(ExternalAPIError, match=f"HTTP {status}"):
        await _storage().put(KEY, b"x", "text/plain")
    assert waits == [] and len(seen) == 1, "a 4xx, and a 5xx that is not a transient outage, is final"


@pytest.mark.parametrize("fault", [httpx.ConnectError("connection reset"), httpx.ReadTimeout("timed out"),
                                    httpx.RemoteProtocolError("connection closed")])
async def test_a_network_fault_or_timeout_is_retried(monkeypatch, fault):
    waits, seen = _install(monkeypatch, [fault, 200])
    assert await _storage().put(KEY, PDF, "application/pdf") == KEY
    assert waits == [1.0] and len(seen) == 2


async def test_a_put_gives_up_after_three_attempts(monkeypatch):
    waits, seen = _install(monkeypatch, [httpx.ConnectError("connection reset") for _ in range(3)])
    with pytest.raises(ExternalAPIError, match="ConnectError"):
        await _storage().put(KEY, PDF, "application/pdf")
    assert waits == [1.0, 2.0] and len(seen) == 3


async def test_a_503_gives_up_after_three_attempts(monkeypatch):
    body = b'{"error":"storage_unavailable"}'
    waits, seen = _install(monkeypatch, [(503, body) for _ in range(3)])
    with pytest.raises(ExternalAPIError, match="storage_unavailable") as raised:
        await _storage().put(KEY, PDF, "application/pdf")
    assert "HTTP 503" in str(raised.value)
    assert waits == [1.0, 2.0] and len(seen) == 3


async def test_a_get_is_not_retried(monkeypatch):
    waits, seen = _install(monkeypatch, [503, 200])
    with pytest.raises(ExternalAPIError, match="HTTP 503"):
        await _storage().get(KEY)
    assert waits == [] and len(seen) == 1 and seen[0][0] == "GET"
