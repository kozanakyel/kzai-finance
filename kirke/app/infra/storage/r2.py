"""Report files in the R2 bucket ``kirke-reports``, written by the desk itself over R2's S3 API.

The desk uses the account's R2 key (``R2_ENDPOINT``, ``R2_ACCESS_KEY_ID``, ``R2_SECRET_ACCESS_KEY``,
the same lines the nightly backup reads), scoped in Cloudflare to ``kzai-backups`` and
``kirke-reports``. The site's Worker only reads the bucket, through its binding, to serve the pages.

A transient failure (HTTP 500/502/503/504, throttling, a dropped connection) is tried again by
botocore's ``standard`` retry mode; putting the same key again writes the same file. The key rules
the Worker used to check live here: four top folders, no empty or ``..`` segment, and a delete takes
one folder, never a whole top folder.
"""
from __future__ import annotations

import asyncio
import re
from typing import Any

from app.config.settings import settings
from app.shared.errors import ExternalAPIError

TOP = frozenset({"weekly", "answers", "runs", "u"})
_SEGMENT = re.compile(r"^(?!\.{1,2}$)[A-Za-z0-9._-]{1,128}$")
ATTEMPTS = 5


def check_key(key: str) -> str:
    """A key the desk may write: under one of the four top folders, two to six plain segments."""
    parts = key.split("/")
    if len(key) > 512 or not 2 <= len(parts) <= 6 or parts[0] not in TOP or not all(_SEGMENT.match(p) for p in parts):
        raise ExternalAPIError(f"the report store refused {key!r}: not a key of the bucket layout")
    return key


def check_prefix(prefix: str) -> str:
    """A folder the desk may delete at once: at least two segments deep, never a whole top folder."""
    parts = prefix.strip("/").split("/")
    if len(parts) < 2 or parts[0] not in TOP or not all(_SEGMENT.match(p) for p in parts):
        raise ExternalAPIError(f"the report store will not delete {prefix!r}: one folder at a time")
    return "/".join(parts) + "/"


def _client() -> Any:
    if not (settings.r2_endpoint and settings.r2_access_key_id and settings.r2_secret_access_key):
        raise ExternalAPIError("R2 is not configured: set R2_ENDPOINT, R2_ACCESS_KEY_ID and R2_SECRET_ACCESS_KEY")
    import boto3
    from botocore.config import Config

    return boto3.client("s3", endpoint_url=settings.r2_endpoint, region_name="auto",
                        aws_access_key_id=settings.r2_access_key_id,
                        aws_secret_access_key=settings.r2_secret_access_key,
                        config=Config(retries={"mode": "standard", "total_max_attempts": ATTEMPTS},
                                      connect_timeout=10, read_timeout=60))


def _status(exc: Exception) -> int | None:
    response = getattr(exc, "response", None) or {}
    return response.get("ResponseMetadata", {}).get("HTTPStatusCode")


class R2Storage:
    def __init__(self, bucket: str | None = None, client: Any = None) -> None:
        self.bucket = bucket or settings.report_bucket
        self._s3 = client

    @property
    def s3(self) -> Any:
        if self._s3 is None:
            self._s3 = _client()
        return self._s3

    async def _call(self, what: str, method: str, **kwargs) -> Any:
        from botocore.exceptions import BotoCoreError, ClientError

        try:
            return await asyncio.to_thread(getattr(self.s3, method), Bucket=self.bucket, **kwargs)
        except (BotoCoreError, ClientError) as exc:
            status = _status(exc)
            raise ExternalAPIError(f"the report store could not {what}: "
                                   f"{f'HTTP {status} ' if status else ''}{type(exc).__name__}: {exc}"[:300]) from exc

    async def put(self, key: str, data: bytes, content_type: str) -> str:
        await self._call(f"store {key}", "put_object", Key=check_key(key), Body=bytes(data), ContentType=content_type)
        return key

    async def get(self, key: str) -> bytes:
        answer = await self._call(f"read {key}", "get_object", Key=key)
        return await asyncio.to_thread(answer["Body"].read)

    async def exists(self, key: str) -> bool:
        try:
            await self._call(f"look for {key}", "head_object", Key=key)
        except ExternalAPIError as exc:
            if _status(exc.__cause__) == 404:
                return False
            raise
        return True

    async def delete_prefix(self, prefix: str) -> int:
        prefix = check_prefix(prefix)
        deleted, token = 0, None
        while True:
            page = await self._call(f"list {prefix}", "list_objects_v2", Prefix=prefix,
                                    **({"ContinuationToken": token} if token else {}))
            keys = [{"Key": item["Key"]} for item in page.get("Contents", [])]
            if keys:
                await self._call(f"delete {prefix}", "delete_objects", Delete={"Objects": keys, "Quiet": True})
                deleted += len(keys)
            if not page.get("IsTruncated"):
                return deleted
            token = page["NextContinuationToken"]

    def location(self, key: str) -> str:
        return f"r2://{self.bucket}/{key}"
