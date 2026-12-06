"""Report files in the R2 bucket ``kirke-reports``, written through the site's Worker.

The Worker on kirkeai.org holds the bucket binding and serves the finished pages from it; the
desk sends it each file with the key they share (``KIRKE_API_KEY``). So the server keeps no
report files and needs no storage credentials of its own. Same four methods and the same keys
as the local folder.

A put is the same file if it is sent again, so a transient failure is tried up to three times:
about a second, then about two. HTTP 500, 502, 503 and 504 count (R2's 10043 is a 503 from the
Worker), and so does a connection that fails or times out. A 4xx is the file being refused and
is not tried again.
"""
from __future__ import annotations

import asyncio

import httpx

from app.config.settings import settings
from app.shared.errors import ExternalAPIError
from app.shared.logger import get_logger

BUCKET = "kirke-reports"
ATTEMPTS = 3
RETRY_STATUS = frozenset({500, 502, 503, 504})
RETRY_WAIT_S = (1.0, 2.0)

logger = get_logger("storage.site")


class SiteStorage:
    def __init__(self, base_url: str | None = None, key: str | None = None) -> None:
        self.base_url = (base_url or settings.report_store_url or settings.public_base_url).rstrip("/")
        self.key = key if key is not None else settings.kirke_api_key

    async def _send(self, method: str, path: str, **kwargs) -> httpx.Response:
        headers = {"Authorization": f"Bearer {self.key}", **kwargs.pop("headers", {})}
        try:
            async with httpx.AsyncClient(timeout=60.0) as client:
                return await client.request(method, f"{self.base_url}{path}", headers=headers, **kwargs)
        except httpx.HTTPError as exc:
            raise ExternalAPIError(f"the report store did not answer: {type(exc).__name__}") from exc

    async def put(self, key: str, data: bytes, content_type: str) -> str:
        """Store one file. A transient failure is tried again; a refusal (HTTP 4xx) is not."""
        for attempt in range(1, ATTEMPTS + 1):
            try:
                answer = await self._send("PUT", f"/api/files/{key}", content=data,
                                          headers={"content-type": content_type})
            except ExternalAPIError as exc:
                if attempt == ATTEMPTS:
                    raise
                await self._retry(key, attempt, str(exc))
                continue
            if answer.status_code == 200:
                return key
            if answer.status_code in RETRY_STATUS and attempt < ATTEMPTS:
                await self._retry(key, attempt, f"HTTP {answer.status_code}")
                continue
            raise ExternalAPIError(f"the report store refused {key}: HTTP {answer.status_code} {answer.text[:120]}")

    async def _retry(self, key: str, attempt: int, reason: str) -> None:
        wait = RETRY_WAIT_S[attempt - 1]
        logger.warning("put %s failed (%s); retrying in %.0fs (attempt %s of %s)",
                       key, reason, wait, attempt + 1, ATTEMPTS)
        await asyncio.sleep(wait)

    async def get(self, key: str) -> bytes:
        answer = await self._send("GET", f"/api/files/{key}")
        if answer.status_code != 200:
            raise ExternalAPIError(f"the report store has no {key}: HTTP {answer.status_code}")
        return answer.content

    async def exists(self, key: str) -> bool:
        return (await self._send("HEAD", f"/api/files/{key}")).status_code == 200

    async def delete_prefix(self, prefix: str) -> int:
        answer = await self._send("DELETE", "/api/files", params={"prefix": prefix.rstrip("/") + "/"})
        if answer.status_code != 200:
            raise ExternalAPIError(f"the report store could not delete {prefix}: HTTP {answer.status_code}")
        return int(answer.json().get("deleted", 0))

    def location(self, key: str) -> str:
        return f"r2://{BUCKET}/{key}"
