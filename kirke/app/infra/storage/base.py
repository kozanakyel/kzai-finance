"""Where Kirke's files live: the R2 bucket ``kirke-reports``, reached through the site Worker.

Keys (the site serves the public ones; ``runs/`` is never served):

    weekly/index.json                      the published issues, newest first     /weekly
    weekly/{n}/index.html, report.pdf      issue n                                /weekly/{n}
    weekly/drafts/{secret}/...             a draft waiting for the owner           /weekly/drafts/{secret}  (unlisted)
    answers/{code}/{secret}/...            the answer to one question              /a/{code}/{secret}       (unlisted)
    runs/{run_id}/evidence.json, findings.json, cost.json, charts/{id}.svg|png    private: the run's record

``code`` is the subscriber's random folder code (never the email); ``secret`` is random. There is
no local folder: tests use :class:`app.infra.storage.memory.MemoryStore`.
"""
from __future__ import annotations

import secrets
from datetime import date
from typing import Protocol

_BASE32 = "abcdefghijklmnopqrstuvwxyz234567"
WEEKLY_INDEX = "weekly/index.json"


def _random(n: int) -> str:
    return "".join(secrets.choice(_BASE32) for _ in range(n))


def new_rid() -> str:
    return _random(6)


def new_code() -> str:
    """A subscriber's folder code: eight random base32 characters."""
    return _random(8)


def new_secret() -> str:
    """The unguessable part of an unlisted address: 24 base32 characters (120 bits)."""
    return _random(24)


def run_prefix(run_id: int) -> str:
    return f"runs/{run_id}"


def weekly_draft_prefix(secret: str) -> str:
    return f"weekly/drafts/{secret}"


def weekly_issue_prefix(number: int) -> str:
    return f"weekly/{number}"


def answer_prefix(code: str, secret: str) -> str:
    return f"answers/{code}/{secret}"


def public_link(prefix: str, base: str | None = None) -> str:
    """The address a person opens for a stored prefix (``runs/`` has none)."""
    from app.config.settings import settings

    root = (base or settings.public_base_url).rstrip("/")
    parts = prefix.strip("/").split("/")
    if parts[0] == "weekly":
        return f"{root}/{'/'.join(parts)}"
    if parts[0] == "answers" and len(parts) == 3:
        return f"{root}/a/{parts[1]}/{parts[2]}"
    if parts[0] == "u" and len(parts) == 3:
        return f"{root}/r/{parts[1]}/{parts[2]}"
    raise ValueError(f"{prefix!r} has no public address")


# The old per-reader layout, kept until the site serves the new one.
def report_prefix(code: str, day: date, rid: str) -> str:
    return f"u/{code}/{day:%y%m%d}-{rid}"


def public_url(base: str, code: str, day: date, rid: str) -> str:
    return f"{base.rstrip('/')}/r/{code}/{day:%y%m%d}-{rid}"


def report_storage() -> "ReportStorage":
    """The R2 bucket, through the site Worker. There is no local folder: tests pass a memory store."""
    from app.infra.storage.site import SiteStorage

    return SiteStorage()


class ReportStorage(Protocol):
    """A bucket of files. ``put`` returns the key it stored under."""

    async def put(self, key: str, data: bytes, content_type: str) -> str: ...

    async def get(self, key: str) -> bytes: ...

    async def exists(self, key: str) -> bool: ...

    async def delete_prefix(self, prefix: str) -> int: ...

    def location(self, key: str) -> str:
        """Where a person can find the stored file (a bucket key on R2)."""
        ...


FileStore = ReportStorage
