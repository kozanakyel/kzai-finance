"""Report files in the R2 bucket ``kirke-reports``, written through the site's Worker.

The Worker on kirkeai.org holds the bucket binding and serves the finished pages from it; the
desk sends it each file with the key they share (``KIRKE_API_KEY``). So the server keeps no
report files and needs no storage credentials of its own. Same four methods and the same keys
as the local folder.
"""
from __future__ import annotations

import httpx

from app.config.settings import settings
from app.shared.errors import ExternalAPIError

BUCKET = "kirke-reports"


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
        answer = await self._send("PUT", f"/api/files/{key}", content=data, headers={"content-type": content_type})
        if answer.status_code != 200:
            raise ExternalAPIError(f"the report store refused {key}: HTTP {answer.status_code} {answer.text[:120]}")
        return key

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
