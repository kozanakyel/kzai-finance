"""Where report files live. Keys follow the R2 bucket layout, whatever the adapter:

    u/{code}/{yymmdd}-{rid}/index.html, report.pdf, c1..cN.png, meta.json

``code`` is the subscriber's random folder code (never the email) and ``rid`` is six random
base32 characters. The public link is ``{public_base_url}/r/{code}/{yymmdd}-{rid}``.
"""
from __future__ import annotations

import secrets
from datetime import date
from typing import Protocol

_BASE32 = "abcdefghijklmnopqrstuvwxyz234567"


def new_rid() -> str:
    return "".join(secrets.choice(_BASE32) for _ in range(6))


def new_code() -> str:
    """A subscriber's folder code: eight random base32 characters."""
    return "".join(secrets.choice(_BASE32) for _ in range(8))


def report_prefix(code: str, day: date, rid: str) -> str:
    return f"u/{code}/{day:%y%m%d}-{rid}"


def public_url(base: str, code: str, day: date, rid: str) -> str:
    return f"{base.rstrip('/')}/r/{code}/{day:%y%m%d}-{rid}"


def report_storage() -> "ReportStorage":
    """Where this desk keeps report files: the R2 bucket when a store URL is set, else the local folder."""
    from desk.config.settings import settings

    if settings.report_store_url:
        from desk.infra.storage.site import SiteStorage

        return SiteStorage()
    from desk.infra.storage.local import LocalStorage

    return LocalStorage()


class ReportStorage(Protocol):
    """A bucket of report files. ``put`` returns the key it stored under."""

    async def put(self, key: str, data: bytes, content_type: str) -> str: ...

    async def get(self, key: str) -> bytes: ...

    async def exists(self, key: str) -> bool: ...

    async def delete_prefix(self, prefix: str) -> int: ...

    def location(self, key: str) -> str:
        """Where a person can find the stored file (a path here, a bucket key on R2)."""
        ...
